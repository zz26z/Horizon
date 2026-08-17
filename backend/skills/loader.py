"""Load small project-owned skill files by challenge category."""

from __future__ import annotations

from pathlib import Path

SUPPORTED_CATEGORIES = ("general", "web", "crypto", "misc")


class SkillLoader:
    """Reads one ``SKILL.md`` per supported challenge category."""

    def __init__(self, skills_root: str | Path | None = None) -> None:
        if skills_root is None:
            skills_root = Path(__file__).resolve().parents[2] / "skills"
        self.skills_root = Path(skills_root).resolve()

    def _path_for(self, category: str) -> Path:
        safe = category if category in SUPPORTED_CATEGORIES else "general"
        return self.skills_root / safe / "SKILL.md"

    def load(self, category: str) -> str:
        path = self._path_for(category)
        if path.is_file():
            return path.read_text(encoding="utf-8")
        fallback = self.skills_root / "general" / "SKILL.md"
        if fallback.is_file():
            return fallback.read_text(encoding="utf-8")
        return ""
