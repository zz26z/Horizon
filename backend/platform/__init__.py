"""Offline platform abstraction for CTF competitions."""

from backend.platform.base import Platform
from backend.platform.mock_platform import MockPlatform
from backend.platform.models import (
    Attachment,
    Challenge,
    ChallengeSummary,
    CompetitionInfo,
    EnvironmentInfo,
    SubmissionResult,
)

__all__ = [
    "Platform",
    "MockPlatform",
    "Attachment",
    "Challenge",
    "ChallengeSummary",
    "CompetitionInfo",
    "EnvironmentInfo",
    "SubmissionResult",
]
