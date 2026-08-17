"""Reject candidate flags that are not supported by actual tool output."""

from __future__ import annotations

import re
from dataclasses import dataclass

from backend.evidence.store import EvidenceStore

DEFAULT_FLAG_PATTERN = r"flag\{[^}\r\n]{1,200}\}"

_PLACEHOLDERS = {
    "flag{...}",
    "flag{placeholder}",
    "flag{example}",
    "flag{test}",
    "ctf{flag}",
    "ctf{placeholder}",
}


@dataclass(frozen=True)
class CandidateFlag:
    value: str
    challenge_id: str
    source: str = "tool_output"


@dataclass(frozen=True)
class EvidenceResult:
    accepted: bool
    reason: str
    candidate: CandidateFlag | None = None


class EvidenceGate:
    """Require every accepted flag to appear in collected tool observations."""

    def __init__(self, flag_pattern: str | None = None) -> None:
        self.flag_pattern = flag_pattern or DEFAULT_FLAG_PATTERN

    def extract_flags(self, text: str) -> list[str]:
        matches = re.findall(self.flag_pattern, text, flags=re.IGNORECASE)
        values: list[str] = []
        for match in matches:
            if isinstance(match, tuple):
                value = next((part for part in match if isinstance(part, str)), "")
            else:
                value = str(match)
            if value.strip():
                values.append(value.strip())
        return values

    def _is_placeholder(self, value: str) -> bool:
        lowered = value.lower()
        return lowered in _PLACEHOLDERS or "placeholder" in lowered

    def evaluate(
        self,
        claim: str,
        evidence: EvidenceStore,
        challenge_id: str,
    ) -> EvidenceResult:
        for value in self.extract_flags(claim):
            if self._is_placeholder(value):
                continue
            if evidence.is_flag_seen(value):
                return EvidenceResult(accepted=False, reason=f"duplicate flag: {value}")
            if evidence.contains(value):
                evidence.mark_flag_seen(value)
                candidate = CandidateFlag(
                    value=value,
                    challenge_id=challenge_id,
                    source="tool_output",
                )
                return EvidenceResult(
                    accepted=True,
                    reason="flag present in tool output",
                    candidate=candidate,
                )
        return EvidenceResult(
            accepted=False,
            reason="candidate flag not found in tool output",
        )
