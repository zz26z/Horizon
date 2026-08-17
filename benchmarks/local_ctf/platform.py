"""Benchmark Platform that isolates private answers from the solver."""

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


class BenchmarkPlatform(Platform):
    """Exposes only public case data; private answers are evaluator-only."""

    def __init__(self, case_dir: str | Path) -> None:
        self.case_dir = Path(case_dir).resolve()
        self._data = self._read_json(self.case_dir / "challenge.json")
        self._connection_info: dict[str, str] = {}
        self._closed = False

    def _read_json(self, path: Path) -> dict[str, Any]:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"benchmark fixture must be a JSON object: {path}")
        return data

    @property
    def case_id(self) -> str:
        return str(self._data["challenge_id"])

    def set_connection_info(self, challenge_id: str, connection_info: str) -> None:
        if challenge_id != self.case_id:
            raise KeyError(f"unknown challenge: {challenge_id}")
        self._connection_info[challenge_id] = connection_info

    def get_expected_flag(self, challenge_id: str) -> str:
        if challenge_id != self.case_id:
            raise KeyError(f"unknown challenge: {challenge_id}")
        flag_file = self.case_dir / "private" / "expected_flag.txt"
        return flag_file.read_text(encoding="utf-8").strip()

    def get_competition_info(self) -> CompetitionInfo:
        return CompetitionInfo(
            competition_id="local-benchmark",
            name="Local CTF Benchmark",
            flag_pattern=self._data.get("flag_pattern"),
            metadata={"benchmark_version": 1},
        )

    def list_challenges(self) -> list[ChallengeSummary]:
        return [
            ChallengeSummary(
                challenge_id=self.case_id,
                title=str(self._data["title"]),
                category=self._data.get("category"),
                status="available",
            )
        ]

    def _public_attachments(self) -> list[Attachment]:
        public_dir = self.case_dir / "public"
        if not public_dir.is_dir():
            return []
        attachments: list[Attachment] = []
        for file in sorted(public_dir.rglob("*")):
            if file.is_file():
                relative = file.relative_to(public_dir).as_posix()
                attachments.append(
                    Attachment(
                        name=file.name,
                        reference=relative,
                        local_path=file.resolve(),
                    )
                )
        return attachments

    def get_challenge(self, challenge_id: str) -> Challenge:
        if challenge_id != self.case_id:
            raise KeyError(f"unknown challenge: {challenge_id}")

        connection_info = self._connection_info.get(
            challenge_id,
            self._data.get("connection_info") or "",
        )
        status = "running" if challenge_id in self._connection_info else "stopped"
        return Challenge(
            challenge_id=challenge_id,
            title=str(self._data["title"]),
            description=str(self._data.get("description", "")),
            category=self._data.get("category"),
            attachments=self._public_attachments(),
            environment=EnvironmentInfo(
                status=status,
                connection_info=connection_info,
                metadata={},
            ),
            flag_pattern=self._data.get("flag_pattern"),
            metadata=dict(self._data.get("metadata") or {}),
        )

    def download_attachment(self, attachment: Attachment, target_dir: str | Path) -> Path:
        if attachment.local_path is None:
            raise ValueError("attachment has no resolved local_path")
        source = Path(attachment.local_path).resolve()
        public_dir = (self.case_dir / "public").resolve()
        if not source.is_relative_to(public_dir):
            raise ValueError("attachment source escapes public directory")

        target = Path(target_dir)
        target.mkdir(parents=True, exist_ok=True)
        destination = target / Path(attachment.name).name
        shutil.copy2(source, destination)
        return destination

    def get_environment(self, challenge_id: str) -> EnvironmentInfo:
        return self.get_challenge(challenge_id).environment or EnvironmentInfo(
            status="stopped", connection_info=""
        )

    def start_environment(self, challenge_id: str) -> EnvironmentInfo:
        current = self.get_environment(challenge_id)
        return EnvironmentInfo(status="running", connection_info=current.connection_info)

    def stop_environment(self, challenge_id: str) -> EnvironmentInfo:
        current = self.get_environment(challenge_id)
        return EnvironmentInfo(status="stopped", connection_info=current.connection_info)

    def submit_flag(self, challenge_id: str, flag: str) -> SubmissionResult:
        expected = self.get_expected_flag(challenge_id)
        accepted = flag.strip() == expected
        return SubmissionResult(
            accepted=accepted,
            message="correct" if accepted else "incorrect",
            submission_id=str(uuid.uuid4()),
        )

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
