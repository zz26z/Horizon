"""Minimal, framework-independent data models for the Platform layer."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class CompetitionInfo:
    competition_id: str
    name: str
    flag_pattern: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ChallengeSummary:
    challenge_id: str
    title: str
    category: str | None = None
    status: str = "available"


@dataclass(frozen=True)
class Attachment:
    name: str
    reference: str
    local_path: Path | None = None


@dataclass(frozen=True)
class EnvironmentInfo:
    status: str
    connection_info: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Challenge:
    challenge_id: str
    title: str
    description: str
    category: str | None = None
    attachments: list[Attachment] = field(default_factory=list)
    environment: EnvironmentInfo | None = None
    flag_pattern: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SubmissionResult:
    accepted: bool
    message: str
    submission_id: str | None = None
