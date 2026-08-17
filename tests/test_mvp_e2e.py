"""End-to-end offline mock challenge flow tests."""

from __future__ import annotations

import json
from pathlib import Path

from backend.mvp_runner import run_mock_challenge
from backend.mvp_sandbox import LocalSandbox, SandboxToolExecutor
from backend.platform.mock_platform import MockPlatform
from backend.providers.base import ProviderResponse, ProviderToolCall
from backend.providers.stub import StubProvider
from backend.tracing import SolverTracer

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "fixtures" / "mock_challenges"


def _success_provider() -> StubProvider:
    return StubProvider(
        responses=[
            ProviderResponse(
                tool_call=ProviderToolCall(name="bash", arguments={"command": "cat flag.txt"})
            ),
            ProviderResponse(text="I found flag{mock_web_success}"),
        ]
    )


def _hallucination_provider() -> StubProvider:
    return StubProvider(
        responses=[
            ProviderResponse(
                tool_call=ProviderToolCall(name="bash", arguments={"command": "echo no flag here"})
            ),
            ProviderResponse(text="I found flag{fake_hallucinated}"),
        ]
    )


def _tracer(tmp_path: Path) -> SolverTracer:
    return SolverTracer(
        challenge_name="web-basic",
        model_id="stub",
        log_dir=str(tmp_path / "logs"),
    )


def test_full_web_basic_success(tmp_path: Path) -> None:
    platform = MockPlatform(fixture_root=FIXTURE_ROOT)
    distfiles = tmp_path / "distfiles"
    distfiles.mkdir()
    (distfiles / "flag.txt").write_text("flag{mock_web_success}", encoding="utf-8")

    tools = SandboxToolExecutor(LocalSandbox(cwd=distfiles))
    tracer = _tracer(tmp_path)

    result = run_mock_challenge(
        platform=platform,
        challenge_id="web-basic",
        provider=_success_provider(),
        tools=tools,
        confirmation_mode="auto_accept",
        tracer=tracer,
    )
    tracer.close()

    assert result.accepted is True
    assert result.flag == "flag{mock_web_success}"
    assert result.submission_attempted is True
    assert result.submission is not None
    assert result.submission.accepted is True
    assert result.evidence is not None
    assert result.evidence.accepted is True

    trace_lines = [json.loads(line) for line in Path(tracer.path).read_text().splitlines()]
    trace_types = {line["type"] for line in trace_lines}
    for expected in {
        "challenge_loaded",
        "classification",
        "skill_loaded",
        "provider_turn",
        "tool_call",
        "tool_result",
        "candidate_flag",
        "confirmation_result",
        "mock_submission_result",
    }:
        assert expected in trace_types


def test_hallucinated_flag_cannot_submit(tmp_path: Path) -> None:
    platform = MockPlatform(fixture_root=FIXTURE_ROOT)
    tools = SandboxToolExecutor(LocalSandbox(cwd=tmp_path))
    tracer = _tracer(tmp_path)

    result = run_mock_challenge(
        platform=platform,
        challenge_id="web-basic",
        provider=_hallucination_provider(),
        tools=tools,
        confirmation_mode="auto_accept",
        tracer=tracer,
    )
    tracer.close()

    assert result.accepted is False
    assert result.submission_attempted is False
    assert result.submission is None
    assert result.flag is None
    assert result.evidence is not None
    assert result.evidence.accepted is False
