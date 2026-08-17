"""Provider interface used by the offline single solver."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ProviderToolCall:
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ProviderResponse:
    text: str | None = None
    tool_call: ProviderToolCall | None = None
    usage: dict[str, int] | None = None
    latency_ms: float | None = None
    model: str | None = None
    finish_reason: str | None = None


class Provider(ABC):
    """Smallest useful provider contract: prompt in, response out."""

    @abstractmethod
    def generate(self, prompt: str) -> ProviderResponse:
        """Return the next tool call or final text for the given prompt."""
