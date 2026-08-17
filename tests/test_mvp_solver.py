"""Tests for StubProvider and the offline single solver loop."""

from __future__ import annotations

from backend.classifier import Classification
from backend.mvp_solver import SingleSolver, SolverRun
from backend.platform.models import Challenge
from backend.providers.base import ProviderResponse, ProviderToolCall
from backend.providers.stub import StubProvider


class _FakeTools:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    def execute(self, name: str, arguments: dict) -> str:
        self.calls.append((name, arguments))
        return "hello from tool"


def _challenge() -> Challenge:
    return Challenge(challenge_id="web-basic", title="Web Basics", description="A web challenge.")


def test_stub_provider_returns_scripted_responses() -> None:
    provider = StubProvider(
        responses=[
            ProviderResponse(tool_call=ProviderToolCall(name="bash", arguments={"command": "echo hi"})),
            ProviderResponse(text="done"),
        ]
    )
    first = provider.generate("prompt 1")
    second = provider.generate("prompt 2")
    third = provider.generate("prompt 3")

    assert first.tool_call is not None
    assert first.tool_call.name == "bash"
    assert second.text == "done"
    assert third.text == "No more stub responses."
    assert len(provider.calls) == 3


def test_single_solver_runs_tool_then_returns_final_claim() -> None:
    provider = StubProvider(
        responses=[
            ProviderResponse(tool_call=ProviderToolCall(name="bash", arguments={"command": "echo hi"})),
            ProviderResponse(text="flag found"),
        ]
    )
    tools = _FakeTools()
    solver = SingleSolver(
        challenge=_challenge(),
        classification=Classification(
            category="web",
            confidence=1.0,
            reason="platform",
            recommended_skills=["web"],
        ),
        skill_text="web skill",
        provider=provider,
        tools=tools,
    )

    run = solver.solve()

    assert isinstance(run, SolverRun)
    assert len(run.observations) == 1
    assert run.observations[0].tool_name == "bash"
    assert run.final_claim == "flag found"
    assert len(tools.calls) == 1
