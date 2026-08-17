"""Tests for evidence gated candidate flags."""

from __future__ import annotations

from backend.evidence.gate import EvidenceGate
from backend.evidence.store import EvidenceStore


def test_real_evidence_accepted() -> None:
    evidence = EvidenceStore()
    evidence.add("tool output: flag{mock_web_success}")
    result = EvidenceGate().evaluate(
        "I found flag{mock_web_success}",
        evidence,
        challenge_id="web-basic",
    )
    assert result.accepted is True
    assert result.candidate is not None
    assert result.candidate.value == "flag{mock_web_success}"
    assert result.candidate.source == "tool_output"


def test_hallucinated_flag_rejected() -> None:
    evidence = EvidenceStore()
    evidence.add("tool output: no flag here")
    result = EvidenceGate().evaluate(
        "I found flag{fake_hallucinated}",
        evidence,
        challenge_id="web-basic",
    )
    assert result.accepted is False
    assert result.candidate is None


def test_duplicate_flag_rejected() -> None:
    evidence = EvidenceStore()
    evidence.add("flag{mock_web_success}")
    gate = EvidenceGate()
    first = gate.evaluate("flag{mock_web_success}", evidence, challenge_id="web-basic")
    second = gate.evaluate("flag{mock_web_success}", evidence, challenge_id="web-basic")
    assert first.accepted is True
    assert second.accepted is False
    assert "duplicate" in second.reason


def test_placeholder_flag_rejected() -> None:
    evidence = EvidenceStore()
    evidence.add("flag{placeholder}")
    result = EvidenceGate().evaluate(
        "I found flag{placeholder}",
        evidence,
        challenge_id="web-basic",
    )
    assert result.accepted is False
