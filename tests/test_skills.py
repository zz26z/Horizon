"""Tests for minimal skill routing."""

from __future__ import annotations

from backend.skills.loader import SkillLoader


def test_skill_routing() -> None:
    loader = SkillLoader()
    assert "Web challenge skill" in loader.load("web")
    assert "Crypto challenge skill" in loader.load("crypto")
    assert "Misc challenge skill" in loader.load("misc")
    assert "General challenge skill" in loader.load("general")


def test_unknown_category_falls_back_to_general() -> None:
    loader = SkillLoader()
    assert "General challenge skill" in loader.load("unknown")
