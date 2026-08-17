"""Local CTF benchmark runner with budgets and metrics."""

from __future__ import annotations

import argparse
import json
import os
import socket
import statistics
import time
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from backend.classifier import classify_challenge
from backend.confirmation import ConfirmationPolicy
from backend.evidence.gate import EvidenceGate
from backend.evidence.store import EvidenceStore
from backend.mvp_sandbox import (
    DockerMvpSandbox,
    LocalSandbox,
    Sandbox,
    SandboxToolExecutor,
)
from backend.mvp_solver import SingleSolver
from backend.providers.base import Provider
from backend.providers.deepseek import DeepSeekProvider
from backend.skills.loader import SkillLoader
from backend.tracing import SolverTracer
from benchmarks.local_ctf.models import (
    BenchmarkCase,
    BenchmarkSummary,
    Budgets,
    ChallengeMetrics,
)
from benchmarks.local_ctf.platform import BenchmarkPlatform
from benchmarks.local_ctf.services import start_web_service

BENCHMARK_VERSION = 1

SandboxFactory = Callable[[Path], Sandbox]
ProviderFactory = Callable[[], Provider]


def discover_cases(cases_root: str | Path) -> list[BenchmarkCase]:
    root = Path(cases_root)
    cases: list[BenchmarkCase] = []
    for challenge_json in sorted(root.glob("*/challenge.json")):
        cases.append(load_case(challenge_json.parent))
    return cases


def load_case(case_dir: str | Path) -> BenchmarkCase:
    case_dir = Path(case_dir).resolve()
    data = json.loads((case_dir / "challenge.json").read_text(encoding="utf-8"))
    metadata = dict(data.get("metadata") or {})
    return BenchmarkCase(
        case_id=str(data["challenge_id"]),
        category=str(data.get("category") or "general"),
        title=str(data["title"]),
        description=str(data.get("description") or ""),
        difficulty=str(metadata.get("difficulty") or "easy"),
        flag_pattern=data.get("flag_pattern"),
        case_dir=case_dir,
        public_dir=case_dir / "public",
        private_dir=case_dir / "private",
        metadata=metadata,
    )


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _env_float(name: str) -> float | None:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def estimate_cost(metrics: ChallengeMetrics) -> float | None:
    input_price = _env_float("DEEPSEEK_PRICE_INPUT_PER_M")
    cached_price = _env_float("DEEPSEEK_PRICE_CACHED_INPUT_PER_M")
    output_price = _env_float("DEEPSEEK_PRICE_OUTPUT_PER_M")
    if input_price is None and output_price is None:
        return None

    input_price = input_price if input_price is not None else 0.0
    cached_price = cached_price if cached_price is not None else input_price
    output_price = output_price if output_price is not None else 0.0
    uncached_input = max(0, metrics.input_tokens - metrics.cached_input_tokens)
    return (
        uncached_input / 1_000_000 * input_price
        + metrics.cached_input_tokens / 1_000_000 * cached_price
        + metrics.output_tokens / 1_000_000 * output_price
    )


def run_case(
    case: BenchmarkCase,
    provider: Provider,
    sandbox_factory: SandboxFactory,
    budgets: Budgets,
    model_name: str,
    output_dir: Path,
    connection_info: str | None = None,
) -> ChallengeMetrics:
    platform = BenchmarkPlatform(case.case_dir)
    if connection_info:
        platform.set_connection_info(case.case_id, connection_info)

    started_at = datetime.now(UTC).isoformat()
    started = time.monotonic()
    tracer = SolverTracer(
        challenge_name=case.case_id,
        model_id=model_name,
        log_dir=str(output_dir / "traces"),
    )

    success = False
    status = "error"
    failure_reason: str | None = None
    candidate_flags: list[str] = []
    rejected_candidates = 0
    submission_attempts = 0
    solver_run = None

    try:
        challenge = platform.get_challenge(case.case_id)
        competition = platform.get_competition_info()
        tracer.event("challenge_loaded", challenge_id=case.case_id, title=challenge.title)

        classification = classify_challenge(challenge)
        tracer.event(
            "classification",
            category=classification.category,
            confidence=classification.confidence,
            reason=classification.reason,
        )

        skill_text = SkillLoader().load(classification.category)
        tracer.event("skill_loaded", category=classification.category)

        distfiles_dir = output_dir / "distfiles"
        distfiles_dir.mkdir(parents=True, exist_ok=True)
        for attachment in challenge.attachments:
            platform.download_attachment(attachment, distfiles_dir)

        sandbox = sandbox_factory(distfiles_dir)
        tools = SandboxToolExecutor(
            sandbox,
            default_timeout_s=int(budgets.single_tool_timeout_s),
        )
        solver = SingleSolver(
            challenge=challenge,
            classification=classification,
            skill_text=skill_text,
            provider=provider,
            tools=tools,
            max_steps=budgets.max_turns,
            max_tool_calls=budgets.max_tool_calls,
            wall_timeout_s=budgets.wall_timeout_s,
            tracer=tracer,
        )
        solver_run = solver.solve()

        evidence = EvidenceStore()
        for observation in solver_run.observations:
            evidence.add(observation.output)

        gate = EvidenceGate(flag_pattern=challenge.flag_pattern or competition.flag_pattern)
        evidence_result = gate.evaluate(
            solver_run.final_claim or "",
            evidence,
            case.case_id,
        )
        candidate = evidence_result.candidate
        if candidate is not None:
            candidate_flags = [candidate.value]
            tracer.event(
                "candidate_flag",
                flag=candidate.value,
                source=candidate.source,
                challenge_id=candidate.challenge_id,
            )
            confirmation = ConfirmationPolicy(mode="auto_accept").confirm(candidate)
            tracer.event(
                "confirmation_result",
                approved=confirmation.approved,
                reason=confirmation.reason,
            )
            if confirmation.approved:
                submission_attempts = 1
                submission = platform.submit_flag(case.case_id, candidate.value)
                tracer.event(
                    "mock_submission_result",
                    accepted=submission.accepted,
                    message=submission.message,
                    submission_id=submission.submission_id,
                )
        else:
            rejected_candidates = 1 if solver_run.final_claim else 0
            tracer.event(
                "evidence_result",
                accepted=False,
                reason=evidence_result.reason,
            )

        expected_flag = platform.get_expected_flag(case.case_id)
        success = bool(candidate and candidate.value == expected_flag)
        if solver_run.budget_exhausted:
            status = "budget_exhausted"
            failure_reason = "budget exhausted"
        elif success:
            status = "solved"
        else:
            status = "failed"
            failure_reason = (
                evidence_result.reason
                if not evidence_result.accepted
                else "submitted flag did not match ground truth"
            )
    except Exception as exc:
        status = "error"
        failure_reason = str(exc)
    finally:
        tracer.close()

    duration_seconds = time.monotonic() - started
    provider_turns = solver_run.provider_turns if solver_run is not None else []
    observations = solver_run.observations if solver_run is not None else []
    input_tokens = sum(turn.usage.get("input_tokens", 0) for turn in provider_turns if turn.usage)
    output_tokens = sum(turn.usage.get("output_tokens", 0) for turn in provider_turns if turn.usage)
    total_tokens = sum(turn.usage.get("total_tokens", 0) for turn in provider_turns if turn.usage)
    cached_input_tokens = sum(
        turn.usage.get("cached_input_tokens", 0) for turn in provider_turns if turn.usage
    )

    metrics = ChallengeMetrics(
        challenge_id=case.case_id,
        category=case.category,
        model=model_name,
        success=success,
        status=status,
        failure_reason=failure_reason,
        started_at=started_at,
        duration_seconds=duration_seconds,
        model_calls=len(provider_turns),
        tool_calls=len(observations),
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
        cached_input_tokens=cached_input_tokens,
        candidate_flags=candidate_flags,
        rejected_candidates=rejected_candidates,
        submission_attempts=submission_attempts,
        turns=len(provider_turns),
        timeout=budgets.wall_timeout_s,
        budget_exhausted=bool(solver_run and solver_run.budget_exhausted),
        estimated_cost=None,
        metadata={
            "benchmark_version": BENCHMARK_VERSION,
            "difficulty": case.difficulty,
            "budgets": budgets.__dict__,
        },
    )
    metrics.estimated_cost = estimate_cost(metrics)
    return metrics


def run_cases(
    cases: list[BenchmarkCase],
    provider_factory: ProviderFactory,
    sandbox_factory: SandboxFactory,
    budgets: Budgets,
    model_name: str,
    output_dir: Path,
) -> list[ChallengeMetrics]:
    output_dir.mkdir(parents=True, exist_ok=True)
    metrics: list[ChallengeMetrics] = []
    for case in cases:
        server = None
        connection_info: str | None = None
        web_service = case.metadata.get("web_service")
        try:
            if web_service:
                port = _free_port()
                server, _ = start_web_service(str(web_service), case.case_dir, port)
                connection_info = f"http://127.0.0.1:{port}"
            metrics.append(
                run_case(
                    case=case,
                    provider=provider_factory(),
                    sandbox_factory=sandbox_factory,
                    budgets=budgets,
                    model_name=model_name,
                    output_dir=output_dir,
                    connection_info=connection_info,
                )
            )
        finally:
            if server is not None:
                server.shutdown()
                server.server_close()
    return metrics


def compute_summary(metrics: list[ChallengeMetrics]) -> BenchmarkSummary:
    total = len(metrics)
    solved = sum(1 for metric in metrics if metric.success)
    failed = total - solved
    success_by_category: dict[str, dict[str, int]] = {}
    for metric in metrics:
        category = success_by_category.setdefault(metric.category, {"solved": 0, "total": 0})
        category["total"] += 1
        if metric.success:
            category["solved"] += 1

    durations = [metric.duration_seconds for metric in metrics]
    costs = [metric.estimated_cost for metric in metrics if metric.estimated_cost is not None]
    failure_reasons = Counter(
        metric.failure_reason or "unknown" for metric in metrics if not metric.success
    )

    return BenchmarkSummary(
        total_challenges=total,
        solved=solved,
        failed=failed,
        success_rate=(solved / total) if total else 0.0,
        success_by_category=success_by_category,
        average_duration=statistics.mean(durations) if durations else 0.0,
        median_duration=statistics.median(durations) if durations else 0.0,
        total_model_calls=sum(metric.model_calls for metric in metrics),
        total_tool_calls=sum(metric.tool_calls for metric in metrics),
        total_input_tokens=sum(metric.input_tokens for metric in metrics),
        total_output_tokens=sum(metric.output_tokens for metric in metrics),
        estimated_total_cost=(sum(costs) if costs else None),
        failure_reasons=dict(failure_reasons),
    )


def summary_markdown(summary: BenchmarkSummary) -> str:
    lines = [
        "# Local CTF Benchmark Summary",
        "",
        f"- total challenges: {summary.total_challenges}",
        f"- solved: {summary.solved}",
        f"- failed: {summary.failed}",
        f"- success rate: {summary.success_rate:.2%}",
        f"- average duration: {summary.average_duration:.2f}s",
        f"- median duration: {summary.median_duration:.2f}s",
        f"- total model calls: {summary.total_model_calls}",
        f"- total tool calls: {summary.total_tool_calls}",
        f"- total input tokens: {summary.total_input_tokens}",
        f"- total output tokens: {summary.total_output_tokens}",
        f"- estimated total cost: {summary.estimated_total_cost}",
        "",
        "## Success by category",
    ]
    for category, counts in sorted(summary.success_by_category.items()):
        lines.append(f"- {category}: {counts['solved']}/{counts['total']}")
    lines += ["", "## Failure reasons"]
    for reason, count in sorted(summary.failure_reasons.items()):
        lines.append(f"- {reason}: {count}")
    return "\n".join(lines)


def write_outputs(
    metrics: list[ChallengeMetrics],
    summary: BenchmarkSummary,
    output_dir: Path,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "results.jsonl").open("w", encoding="utf-8") as fh:
        for metric in metrics:
            fh.write(json.dumps(metric.to_dict()) + "\n")
    (output_dir / "summary.json").write_text(
        json.dumps(summary.to_dict(), indent=2),
        encoding="utf-8",
    )
    (output_dir / "summary.md").write_text(
        summary_markdown(summary),
        encoding="utf-8",
    )


def _sandbox_factory(kind: str) -> SandboxFactory:
    if kind == "docker":
        return lambda distfiles: DockerMvpSandbox(
            image="ctf-sandbox-mvp",
            challenge_dir=distfiles,
            memory_limit="2g",
            cpu_limit=2,
        )
    return lambda distfiles: LocalSandbox(cwd=distfiles)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the local CTF benchmark")
    parser.add_argument("--case", default=None)
    parser.add_argument("--category", default=None)
    parser.add_argument("--model", default=os.environ.get("DEEPSEEK_MODEL", "deepseek-v4-flash"))
    parser.add_argument("--max-turns", type=int, default=12)
    parser.add_argument("--max-tool-calls", type=int, default=20)
    parser.add_argument("--timeout", type=float, default=300.0)
    parser.add_argument("--single-tool-timeout", type=float, default=30.0)
    parser.add_argument("--output", default=None)
    parser.add_argument("--sandbox", choices=["local", "docker"], default="local")
    args = parser.parse_args(argv)

    cases_root = Path(__file__).resolve().parent / "cases"
    cases = discover_cases(cases_root)
    if args.case:
        cases = [case for case in cases if case.case_id == args.case]
    if args.category:
        cases = [case for case in cases if case.category == args.category]
    if not cases:
        print("No matching benchmark cases.")
        return 1

    if not os.environ.get("DEEPSEEK_API_KEY"):
        print("DeepSeek key missing; cannot run live benchmark.")
        return 1

    output_dir = Path(args.output) if args.output else Path("benchmark-results") / datetime.now().strftime("%Y%m%d-%H%M%S")
    budgets = Budgets(
        max_turns=args.max_turns,
        max_tool_calls=args.max_tool_calls,
        wall_timeout_s=args.timeout,
        single_tool_timeout_s=args.single_tool_timeout,
    )

    def provider_factory() -> Provider:
        return DeepSeekProvider(model=args.model)

    metrics = run_cases(
        cases=cases,
        provider_factory=provider_factory,
        sandbox_factory=_sandbox_factory(args.sandbox),
        budgets=budgets,
        model_name=args.model,
        output_dir=output_dir,
    )
    summary = compute_summary(metrics)
    write_outputs(metrics, summary, output_dir)
    print(f"Benchmark complete: {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
