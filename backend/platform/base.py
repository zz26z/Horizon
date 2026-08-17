"""Platform abstraction — one interface for local mocks and future backends."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from backend.platform.models import (
    Attachment,
    Challenge,
    ChallengeSummary,
    CompetitionInfo,
    EnvironmentInfo,
    SubmissionResult,
)


class Platform(ABC):
    """Synchronous, offline-capable interface to a CTF competition."""

    @abstractmethod
    def get_competition_info(self) -> CompetitionInfo:
        """Return top-level competition metadata."""

    @abstractmethod
    def list_challenges(self) -> list[ChallengeSummary]:
        """Return lightweight summaries for every available challenge."""

    @abstractmethod
    def get_challenge(self, challenge_id: str) -> Challenge:
        """Return the full detail for one challenge."""

    @abstractmethod
    def download_attachment(self, attachment: Attachment, target_dir: str | Path) -> Path:
        """Copy an attachment into ``target_dir`` and return its local path."""

    @abstractmethod
    def get_environment(self, challenge_id: str) -> EnvironmentInfo:
        """Return the current environment state for a challenge."""

    @abstractmethod
    def start_environment(self, challenge_id: str) -> EnvironmentInfo:
        """Start a challenge environment and return its new state."""

    @abstractmethod
    def stop_environment(self, challenge_id: str) -> EnvironmentInfo:
        """Stop a challenge environment and return its new state."""

    @abstractmethod
    def submit_flag(self, challenge_id: str, flag: str) -> SubmissionResult:
        """Submit a candidate flag without performing real network I/O."""

    @abstractmethod
    def close(self) -> None:
        """Release resources. Must be safe to call multiple times."""
