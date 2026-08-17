"""Data models for the local benchmark."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class BenchmarkCase:
    case_id: str
    category: str
    title: str
    description: str
    difficulty: str
    flag_pattern: str | None
    case_dir: Path
    public_dir: Path
    private_dir: Path
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Budgets:
    max_turns: int = 12
    max_tool_calls: int = 20
    wall_timeout_s: float = 300.0
    single_tool_timeout_s: float = 30.0


@dataclass
class ChallengeMetrics:
    challenge_id: str
    category: str
    model: str
    success: bool
    status: str
    failure_reason: str | None
    started_at: str
    duration_seconds: float
    model_calls: int
    tool_calls: int
    input_tokens: int
    output_tokens: int
    total_tokens: int
    cached_input_tokens: int
    candidate_flags: list[str]
    rejected_candidates: int
    submission_attempts: int
    turns: int
    timeout: float
    budget_exhausted: bool
    estimated_cost: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class BenchmarkSummary:
    total_challenges: int
    solved: int
    failed: int
    success_rate: float
    success_by_category: dict[str, dict[str, int]]
    average_duration: float
    median_duration: float
    total_model_calls: int
    total_tool_calls: int
    total_input_tokens: int
    total_output_tokens: int
    estimated_total_cost: float | None
    failure_reasons: dict[str, int]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
