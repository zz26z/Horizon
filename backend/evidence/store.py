"""In-memory evidence store for tool observations."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class EvidenceStore:
    observations: list[str] = field(default_factory=list)
    _seen_flags: set[str] = field(default_factory=set, init=False, repr=False)

    def add(self, text: str) -> None:
        self.observations.append(text)

    def contains(self, text: str) -> bool:
        return any(text in observation for observation in self.observations)

    def mark_flag_seen(self, flag: str) -> None:
        self._seen_flags.add(flag)

    def is_flag_seen(self, flag: str) -> bool:
        return flag in self._seen_flags
