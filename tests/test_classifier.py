"""Tests for the deterministic challenge classifier."""

from __future__ import annotations

from backend.classifier import Classification, classify_challenge
from backend.platform.models import Challenge


def _challenge(title: str, description: str, category: str | None = None) -> Challenge:
    return Challenge(
        challenge_id="test",
        title=title,
        description=description,
        category=category,
    )


def test_platform_web_category_is_trusted() -> None:
    result = classify_challenge(_challenge("Anything", "unrelated", category="web"))
    assert isinstance(result, Classification)
    assert result.category == "web"
    assert result.confidence == 1.0
    assert result.recommended_skills == ["web"]
    assert result.sandbox_profile == "base"


def test_platform_crypto_category_is_trusted() -> None:
    result = classify_challenge(_challenge("Anything", "unrelated", category="crypto"))
    assert result.category == "crypto"


def test_platform_misc_category_is_trusted() -> None:
    result = classify_challenge(_challenge("Anything", "unrelated", category="misc"))
    assert result.category == "misc"


def test_web_hint_without_category() -> None:
    result = classify_challenge(
        _challenge("Login portal", "Find the SQL injection and XSS in this web app.", category=None)
    )
    assert result.category == "web"


def test_unknown_challenge_is_general() -> None:
    result = classify_challenge(_challenge("Mystery box", "No useful description here.", category=None))
    assert result.category == "general"
