"""Human-confirmation abstraction for candidate flag submission."""

from __future__ import annotations

from dataclasses import dataclass

from backend.evidence.gate import CandidateFlag


@dataclass(frozen=True)
class ConfirmationResult:
    approved: bool
    reason: str


class ConfirmationPolicy:
    """Decides whether a candidate flag may be submitted.

    ``manual`` is the safe default: no confirmation means no submission.
    """

    def __init__(self, mode: str = "manual") -> None:
        if mode not in {"auto_accept", "auto_reject", "manual", "interactive"}:
            raise ValueError(f"unsupported confirmation mode: {mode}")
        self.mode = mode

    def confirm(self, candidate: CandidateFlag) -> ConfirmationResult:
        if self.mode == "auto_accept":
            return ConfirmationResult(approved=True, reason="auto_accept")
        if self.mode == "auto_reject":
            return ConfirmationResult(approved=False, reason="auto_reject")
        if self.mode == "interactive":
            answer = input(f"Submit {candidate.value}? [y/N] ").strip().lower()
            if answer in {"y", "yes"}:
                return ConfirmationResult(approved=True, reason="confirmed interactively")
            return ConfirmationResult(approved=False, reason="declined interactively")
        return ConfirmationResult(approved=False, reason="manual confirmation required")
