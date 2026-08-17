"""Offline tests for the local benchmark suite."""

from __future__ import annotations

import json
from pathlib import Path

from backend.mvp_sandbox import LocalSandbox
from backend.providers.base import ProviderResponse, ProviderToolCall
from backend.providers.stub import StubProvider
from benchmarks.local_ctf.models import Budgets
from benchmarks.local_ctf.platform import BenchmarkPlatform
from benchmarks.local_ctf.runner import (
    compute_summary,
    discover_cases,
    estimate_cost,
    load_case,
    run_case,
    write_outputs,
)

CASES_ROOT = Path(__file__).resolve().parents[1] / "benchmarks" / "local_ctf" / "cases"


def _sandbox_factory(kind: str = "local"):
    if kind == "docker":
        from backend.mvp_sandbox import DockerMvpSandbox
        return lambda distfiles: DockerMvpSandbox(
            image="ctf-sandbox-mvp",
            challenge_dir=distfiles,
        )
    return lambda distfiles: LocalSandbox(cwd=distfiles)


def _xor_provider() -> StubProvider:
    command = (
        "python3 -c \"import pathlib; "
        "b=bytes.fromhex(pathlib.Path('ciphertext.txt').read_text().strip()); "
        "print(bytes(c ^ 0x42 for c in b).decode())\""
    )
    return StubProvider(
        responses=[
            ProviderResponse(
                tool_call=ProviderToolCall(name="bash", arguments={"command": command})
            ),
            ProviderResponse(text="I found flag{crypto_xor_01}"),
        ]
    )


def test_discover_cases_finds_eight() -> None:
    cases = discover_cases(CASES_ROOT)
    assert len(cases) == 8
    categories = {case.category for case in cases}
    assert categories == {"web", "crypto", "misc", "general"}


def test_private_flag_is_not_accessible_to_solver() -> None:
    case = load_case(CASES_ROOT / "crypto-xor-01")
    platform = BenchmarkPlatform(case.case_dir)
    challenge = platform.get_challenge(case.case_id)
    flag = "flag{crypto_xor_01}"

    assert flag not in repr(challenge)
    assert flag not in challenge.description
    assert flag not in json.dumps(challenge.__dict__, default=str)
    for attachment in challenge.attachments:
        assert attachment.local_path is not None
        assert flag not in attachment.local_path.read_text(encoding="utf-8")


def test_run_case_with_stub_provider(tmp_path: Path) -> None:
    case = load_case(CASES_ROOT / "crypto-xor-01")
    metrics = run_case(
        case=case,
        provider=_xor_provider(),
        sandbox_factory=_sandbox_factory(),
        budgets=Budgets(),
        model_name="stub",
        output_dir=tmp_path / "run",
    )

    assert metrics.success is True
    assert metrics.status == "solved"
    assert metrics.model_calls == 2
    assert metrics.tool_calls == 1
    assert metrics.submission_attempts == 1
    assert metrics.candidate_flags == ["flag{crypto_xor_01}"]


def test_budget_exhausts_tool_calls(tmp_path: Path) -> None:
    case = load_case(CASES_ROOT / "crypto-xor-01")
    provider = StubProvider(
        responses=[
            ProviderResponse(
                tool_call=ProviderToolCall(name="bash", arguments={"command": "echo one"})
            ),
            ProviderResponse(
                tool_call=ProviderToolCall(name="bash", arguments={"command": "echo two"})
            ),
        ]
    )
    metrics = run_case(
        case=case,
        provider=provider,
        sandbox_factory=_sandbox_factory(),
        budgets=Budgets(max_tool_calls=1, max_turns=5),
        model_name="stub",
        output_dir=tmp_path / "run",
    )

    assert metrics.status == "budget_exhausted"
    assert metrics.budget_exhausted is True
    assert metrics.tool_calls == 1
    assert metrics.success is False


def test_wall_timeout_exhausts_budget(tmp_path: Path) -> None:
    case = load_case(CASES_ROOT / "crypto-xor-01")
    provider = StubProvider(
        responses=[
            ProviderResponse(
                tool_call=ProviderToolCall(name="bash", arguments={"command": "echo hi"})
            )
        ]
    )
    metrics = run_case(
        case=case,
        provider=provider,
        sandbox_factory=_sandbox_factory(),
        budgets=Budgets(wall_timeout_s=0.001),
        model_name="stub",
        output_dir=tmp_path / "run",
    )

    assert metrics.status == "budget_exhausted"
    assert metrics.budget_exhausted is True
    assert metrics.model_calls <= 1


def test_write_outputs_generates_files(tmp_path: Path) -> None:
    case = load_case(CASES_ROOT / "crypto-xor-01")
    metrics = run_case(
        case=case,
        provider=_xor_provider(),
        sandbox_factory=_sandbox_factory(),
        budgets=Budgets(),
        model_name="stub",
        output_dir=tmp_path / "run",
    )
    summary = compute_summary([metrics])
    output_dir = tmp_path / "results"
    write_outputs([metrics], summary, output_dir)

    assert (output_dir / "results.jsonl").is_file()
    assert (output_dir / "summary.json").is_file()
    assert (output_dir / "summary.md").is_file()


def test_estimate_cost_uses_optional_prices(monkeypatch, tmp_path: Path) -> None:
    case = load_case(CASES_ROOT / "crypto-xor-01")
    metrics = run_case(
        case=case,
        provider=_xor_provider(),
        sandbox_factory=_sandbox_factory(),
        budgets=Budgets(),
        model_name="stub",
        output_dir=tmp_path / "run",
    )
    assert estimate_cost(metrics) is None

    monkeypatch.setenv("DEEPSEEK_PRICE_INPUT_PER_M", "0.5")
    monkeypatch.setenv("DEEPSEEK_PRICE_OUTPUT_PER_M", "1.0")
    assert estimate_cost(metrics) == 0.0
