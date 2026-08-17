"""Fully offline scripted provider."""

from __future__ import annotations

from backend.providers.base import Provider, ProviderResponse


class StubProvider(Provider):
    """Returns pre-scripted responses in order; useful for deterministic tests."""

    def __init__(self, responses: list[ProviderResponse] | None = None) -> None:
        self._responses = list(responses or [])
        self._index = 0
        self.calls: list[str] = []

    def generate(self, prompt: str) -> ProviderResponse:
        self.calls.append(prompt)
        if self._index >= len(self._responses):
            return ProviderResponse(text="No more stub responses.")
        response = self._responses[self._index]
        self._index += 1
        return response
