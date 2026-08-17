"""Deterministic, offline challenge classifier."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from backend.platform.models import Challenge

SUPPORTED_CATEGORIES = ("web", "crypto", "misc", "general")

_CATEGORY_ALIASES = {
    "web": "web",
    "web-exploitation": "web",
    "web application": "web",
    "crypto": "crypto",
    "cryptography": "crypto",
    "misc": "misc",
    "miscellaneous": "misc",
}

_WEB_HINTS = (
    "web",
    "http",
    "url",
    "xss",
    "csrf",
    "ssrf",
    "sql injection",
    "sql",
    "cookie",
    "javascript",
    "html",
    "php",
    "flask",
    "django",
    "request",
    "browser",
)

_CRYPTO_HINTS = (
    "crypto",
    "rsa",
    "aes",
    "cipher",
    "encrypt",
    "decrypt",
    "key",
    "xor",
    "base64",
    "hash",
    "signature",
    "nonce",
    "modulus",
    "lattice",
)

_WEB_SUFFIXES = {".html", ".js", ".php", ".css", ".json"}


@dataclass(frozen=True)
class Classification:
    category: str
    confidence: float
    reason: str
    recommended_skills: list[str] = field(default_factory=list)
    sandbox_profile: str = "base"


def _attachment_suffixes(challenge: Challenge) -> set[str]:
    suffixes: set[str] = set()
    for attachment in challenge.attachments:
        suffixes.add(Path(attachment.name).suffix.lower())
    return suffixes


def _hint_score(text: str, hints: tuple[str, ...]) -> int:
    lowered = text.lower()
    return sum(1 for hint in hints if hint in lowered)


def classify_challenge(challenge: Challenge) -> Classification:
    """Classify a challenge using platform metadata and deterministic rules."""
    provided = (challenge.category or "").strip().lower()
    if provided in _CATEGORY_ALIASES:
        category = _CATEGORY_ALIASES[provided]
        return Classification(
            category=category,
            confidence=1.0,
            reason=f"trusted platform category: {provided}",
            recommended_skills=[category],
            sandbox_profile="base",
        )

    text = f"{challenge.title}\n{challenge.description}"
    suffixes = _attachment_suffixes(challenge)
    web_score = _hint_score(text, _WEB_HINTS)
    crypto_score = _hint_score(text, _CRYPTO_HINTS)
    if suffixes & _WEB_SUFFIXES:
        web_score += 1

    if web_score > crypto_score and web_score > 0:
        return Classification(
            category="web",
            confidence=0.8,
            reason=f"title/description/attachments matched web hints (score={web_score})",
            recommended_skills=["web"],
            sandbox_profile="base",
        )
    if crypto_score > 0:
        return Classification(
            category="crypto",
            confidence=0.8,
            reason=f"title/description matched crypto hints (score={crypto_score})",
            recommended_skills=["crypto"],
            sandbox_profile="base",
        )

    return Classification(
        category="general",
        confidence=0.3,
        reason="no supported platform category or matching hints",
        recommended_skills=["general"],
        sandbox_profile="base",
    )
