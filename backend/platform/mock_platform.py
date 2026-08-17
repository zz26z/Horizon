"""Fully offline MockPlatform backed by local challenge fixtures."""

from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path
from typing import Any

from backend.platform.base import Platform
from backend.platform.models import (
    Attachment,
    Challenge,
    ChallengeSummary,
    CompetitionInfo,
    EnvironmentInfo,
    SubmissionResult,
)

COMPETITION_FILE = "competition.json"
CHALLENGE_FILE = "challenge.json"
ATTACHMENTS_DIR = "attachments"
FLAG_FILE = "expected_flag.txt"


def _safe_relative_reference(value: str) -> Path:
    if not value:
        raise ValueError("attachment reference must not be empty")
    path = Path(value)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"attachment reference escapes fixture root: {value!r}")
    return path


def _safe_component(value: str, what: str) -> str:
    if not value or value in (".", ".."):
        raise ValueError(f"{what} must not be empty or a dot path")
    path = Path(value)
    if path.is_absolute() or path.name != value or ".." in path.parts:
        raise ValueError(f"unsafe {what}: {value!r}")
    return value


class MockPlatform(Platform):
    """Local, deterministic Platform implementation with no network access."""

    def __init__(self, fixture_root: str | Path) -> None:
        self.fixture_root = Path(fixture_root).resolve()
        self._environments: dict[str, str] = {}
        self._closed = False

    def _read_json(self, path: Path) -> dict[str, Any]:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"fixture must contain a JSON object: {path}")
        return data

    def _challenge_dir(self, challenge_id: str) -> Path:
        component = _safe_component(challenge_id, "challenge_id")
        challenge_dir = self.fixture_root / component
        if not (challenge_dir / CHALLENGE_FILE).is_file():
            raise KeyError(f"unknown challenge: {challenge_id}")
        return challenge_dir

    def _challenge_ids(self) -> list[str]:
        ids: list[str] = []
        if self.fixture_root.is_dir():
            for child in sorted(self.fixture_root.iterdir()):
                if child.is_dir() and (child / CHALLENGE_FILE).is_file():
                    ids.append(child.name)
        return ids

    def _build_attachments(self, challenge_dir: Path, raw_attachments: Any) -> list[Attachment]:
        if not raw_attachments:
            return []
        if not isinstance(raw_attachments, list):
            raise ValueError("challenge 'attachments' must be a list")

        attachments_root = (challenge_dir / ATTACHMENTS_DIR).resolve()
        attachments: list[Attachment] = []
        for raw in raw_attachments:
            if not isinstance(raw, dict):
                raise ValueError("each attachment must be a JSON object")
            name = str(raw.get("name", "")).strip()
            reference = str(raw.get("reference", "")).strip()
            safe_name = _safe_component(name, "attachment name")
            rel = _safe_relative_reference(reference)

            source = (attachments_root / rel).resolve()
            if not source.is_relative_to(attachments_root):
                raise ValueError(f"attachment reference escapes fixture root: {reference!r}")
            if not source.is_file():
                raise FileNotFoundError(f"attachment not found: {source}")

            attachments.append(Attachment(name=safe_name, reference=reference, local_path=source))
        return attachments

    def _environment_info(self, challenge_id: str) -> EnvironmentInfo:
        status = self._environments.get(challenge_id, "stopped")
        return EnvironmentInfo(status=status, connection_info=f"mock://{challenge_id}")

    def get_competition_info(self) -> CompetitionInfo:
        competition_path = self.fixture_root / COMPETITION_FILE
        if not competition_path.is_file():
            raise FileNotFoundError(f"competition fixture not found: {competition_path}")
        data = self._read_json(competition_path)
        return CompetitionInfo(
            competition_id=str(data["competition_id"]),
            name=str(data["name"]),
            flag_pattern=data.get("flag_pattern"),
            metadata=dict(data.get("metadata") or {}),
        )

    def list_challenges(self) -> list[ChallengeSummary]:
        summaries: list[ChallengeSummary] = []
        for challenge_id in self._challenge_ids():
            challenge_dir = self._challenge_dir(challenge_id)
            data = self._read_json(challenge_dir / CHALLENGE_FILE)
            summaries.append(
                ChallengeSummary(
                    challenge_id=challenge_id,
                    title=str(data["title"]),
                    category=data.get("category"),
                    status=str(data.get("status", "available")),
                )
            )
        return summaries

    def get_challenge(self, challenge_id: str) -> Challenge:
        challenge_dir = self._challenge_dir(challenge_id)
        data = self._read_json(challenge_dir / CHALLENGE_FILE)

        raw_attachments = data.get("attachments", [])
        attachments = self._build_attachments(challenge_dir, raw_attachments)

        return Challenge(
            challenge_id=challenge_id,
            title=str(data["title"]),
            description=str(data.get("description", "")),
            category=data.get("category"),
            attachments=attachments,
            environment=self._environment_info(challenge_id),
            flag_pattern=data.get("flag_pattern"),
            metadata=dict(data.get("metadata") or {}),
        )

    def download_attachment(self, attachment: Attachment, target_dir: str | Path) -> Path:
        _safe_relative_reference(attachment.reference)
        if attachment.local_path is None:
            raise ValueError("attachment has no resolved local_path; obtain it via get_challenge()")

        source = Path(attachment.local_path).resolve()
        if not source.is_relative_to(self.fixture_root):
            raise ValueError(f"attachment source escapes fixture root: {source}")
        if not source.is_file():
            raise FileNotFoundError(f"attachment not found: {source}")

        safe_name = _safe_component(attachment.name, "attachment name")
        target = Path(target_dir)
        target.mkdir(parents=True, exist_ok=True)
        destination = target / safe_name
        shutil.copy2(source, destination)
        return destination

    def get_environment(self, challenge_id: str) -> EnvironmentInfo:
        self._challenge_dir(challenge_id)
        return self._environment_info(challenge_id)

    def start_environment(self, challenge_id: str) -> EnvironmentInfo:
        self._challenge_dir(challenge_id)
        self._environments[challenge_id] = "running"
        return self._environment_info(challenge_id)

    def stop_environment(self, challenge_id: str) -> EnvironmentInfo:
        self._challenge_dir(challenge_id)
        self._environments[challenge_id] = "stopped"
        return self._environment_info(challenge_id)

    def submit_flag(self, challenge_id: str, flag: str) -> SubmissionResult:
        challenge_dir = self._challenge_dir(challenge_id)
        flag_file = challenge_dir / FLAG_FILE
        if not flag_file.is_file():
            raise FileNotFoundError(f"expected flag fixture not found: {flag_file}")

        expected = flag_file.read_text(encoding="utf-8").strip()
        accepted = flag.strip() == expected
        message = "correct" if accepted else "incorrect"
        return SubmissionResult(
            accepted=accepted,
            message=message,
            submission_id=str(uuid.uuid4()),
        )

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._environments.clear()
