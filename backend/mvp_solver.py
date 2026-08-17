"""Offline single-challenge solver loop (one challenge, one provider, one sandbox)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Protocol

from backend.classifier import Classification
from backend.platform.models import Challenge
from backend.providers.base import Provider, ProviderResponse
from backend.tracing import SolverTracer


class ToolExecutor(Protocol):
    """Executes a named tool request and returns its observation text."""

    def execute(self, name: str, arguments: dict[str, Any]) -> str: ...


@dataclass(frozen=True)
class ToolObservation:
    tool_name: str
    arguments: dict[str, Any]
    output: str


@dataclass
class SolverRun:
    challenge_id: str
    classification: Classification
    observations: list[ToolObservation] = field(default_factory=list)
    provider_turns: list[ProviderResponse] = field(default_factory=list)
    final_claim: str | None = None
    max_steps_reached: bool = False
    budget_exhausted: bool = False


@dataclass
class SingleSolver:
    """Deterministic tool-calling loop driven by any offline Provider."""

    challenge: Challenge
    classification: Classification
    skill_text: str
    provider: Provider
    tools: ToolExecutor
    max_steps: int = 8
    max_tool_calls: int | None = None
    wall_timeout_s: float | None = None
    tracer: SolverTracer | None = None

    def _build_prompt(self) -> str:
        connection_info = (
            (self.challenge.environment.connection_info if self.challenge.environment else "")
            or ""
        ).strip()
        attachment_names = [attachment.name for attachment in self.challenge.attachments]
        lines = [
            "You are solving one CTF challenge.",
            f"Challenge: {self.challenge.title}",
            f"Category: {self.classification.category}",
            f"Description: {self.challenge.description or '(none)'}",
            f"Skill guidance:\n{self.skill_text}",
            f"Service connection: {connection_info or '(none)'}",
            f"Public files: {', '.join(attachment_names) if attachment_names else '(none)'}",
            "Use tool calls to gather evidence, then produce a final answer.",
        ]
        return "\n\n".join(lines)

    def solve(self) -> SolverRun:
        prompt = self._build_prompt()
        run = SolverRun(
            challenge_id=self.challenge.challenge_id,
            classification=self.classification,
        )
        started = time.monotonic()
        tool_calls = 0

        for step in range(self.max_steps):
            if self.wall_timeout_s is not None and time.monotonic() - started > self.wall_timeout_s:
                run.budget_exhausted = True
                return run

            response = self.provider.generate(prompt)
            run.provider_turns.append(response)

            if self.tracer is not None:
                self.tracer.event(
                    "provider_turn",
                    step=step + 1,
                    text=(response.text or "")[:500],
                    tool_call=response.tool_call.name if response.tool_call else None,
                )

            if response.tool_call is not None:
                tool_call = response.tool_call
                output = self.tools.execute(tool_call.name, tool_call.arguments)
                tool_calls += 1
                observation = ToolObservation(
                    tool_name=tool_call.name,
                    arguments=tool_call.arguments,
                    output=output,
                )
                run.observations.append(observation)

                if self.tracer is not None:
                    self.tracer.tool_call(tool_call.name, tool_call.arguments, step + 1)
                    self.tracer.tool_result(tool_call.name, output, step + 1)

                if self.max_tool_calls is not None and tool_calls >= self.max_tool_calls:
                    run.budget_exhausted = True
                    return run

                prompt += f"\n\n[tool {tool_call.name} result]\n{output}"
                continue

            if response.text is not None:
                run.final_claim = response.text
                return run

        run.max_steps_reached = True
        run.budget_exhausted = True
        return run
