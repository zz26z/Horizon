"""Tests for candidate flag confirmation."""

from __future__ import annotations

from backend.confirmation import ConfirmationPolicy
from backend.evidence.gate import CandidateFlag


def _candidate() -> CandidateFlag:
    return CandidateFlag(value="flag{mock_web_success}", challenge_id="web-basic")


def test_auto_accept() -> None:
    result = ConfirmationPolicy(mode="auto_accept").confirm(_candidate())
    assert result.approved is True


def test_auto_reject() -> None:
    result = ConfirmationPolicy(mode="auto_reject").confirm(_candidate())
    assert result.approved is False


def test_manual_default_does_not_approve() -> None:
    result = ConfirmationPolicy().confirm(_candidate())
    assert result.approved is False
