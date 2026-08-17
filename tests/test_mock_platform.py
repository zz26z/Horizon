"""Offline tests for the MockPlatform."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest

from backend.platform import MockPlatform
from backend.platform.models import Attachment

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "fixtures" / "mock_challenges"


@pytest.fixture
def platform() -> MockPlatform:
    return MockPlatform(fixture_root=FIXTURE_ROOT)


def test_get_competition_info(platform: MockPlatform) -> None:
    info = platform.get_competition_info()
    assert info.competition_id == "mock-competition"
    assert info.name == "Mock CTF Competition"
    assert info.flag_pattern == "flag\\{[a-z_]+\\}"
    assert info.metadata.get("offline") is True


def test_list_challenges(platform: MockPlatform) -> None:
    summaries = platform.list_challenges()
    assert len(summaries) == 3
    by_id = {item.challenge_id: item for item in summaries}
    assert set(by_id) == {"web-basic", "crypto-basic", "misc-basic"}
    assert by_id["web-basic"].category == "web"
    assert by_id["crypto-basic"].category == "crypto"
    assert by_id["misc-basic"].category == "misc"


def test_get_challenge(platform: MockPlatform) -> None:
    challenge = platform.get_challenge("web-basic")
    assert challenge.challenge_id == "web-basic"
    assert challenge.title == "Web Basics"
    assert challenge.category == "web"
    assert len(challenge.attachments) == 1
    assert challenge.attachments[0].name == "note.txt"
    assert challenge.attachments[0].local_path is not None


def test_unknown_challenge(platform: MockPlatform) -> None:
    with pytest.raises(KeyError):
        platform.get_challenge("does-not-exist")


def test_attachment_download(platform: MockPlatform, tmp_path: Path) -> None:
    challenge = platform.get_challenge("web-basic")
    attachment = challenge.attachments[0]
    destination = platform.download_attachment(attachment, tmp_path)
    assert destination == tmp_path / "note.txt"
    assert destination.is_file()
    assert "mock web challenge" in destination.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "reference",
    [
        "../secret",
        "../../etc/passwd",
        "/absolute/path",
    ],
)
def test_attachment_path_traversal_rejection(
    platform: MockPlatform,
    tmp_path: Path,
    reference: str,
) -> None:
    attachment = Attachment(name="evil", reference=reference)
    with pytest.raises(ValueError):
        platform.download_attachment(attachment, tmp_path)


def test_fixture_attachment_cannot_escape_root(tmp_path: Path) -> None:
    challenge_dir = tmp_path / "evil"
    (challenge_dir / "attachments").mkdir(parents=True)
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")
    (challenge_dir / "challenge.json").write_text(
        '{"challenge_id":"evil","title":"Evil","description":"",'
        '"attachments":[{"name":"secret.txt","reference":"../secret.txt"}]}',
        encoding="utf-8",
    )
    (challenge_dir / "expected_flag.txt").write_text("flag{evil}", encoding="utf-8")

    platform = MockPlatform(fixture_root=tmp_path)
    with pytest.raises(ValueError):
        platform.get_challenge("evil")


def test_environment_lifecycle(platform: MockPlatform) -> None:
    initial = platform.get_environment("web-basic")
    assert initial.status == "stopped"
    assert initial.connection_info == "mock://web-basic"

    running = platform.start_environment("web-basic")
    assert running.status == "running"
    assert running.connection_info == "mock://web-basic"

    stopped = platform.stop_environment("web-basic")
    assert stopped.status == "stopped"


def test_submit_correct_flag(platform: MockPlatform) -> None:
    result = platform.submit_flag("web-basic", "flag{mock_web_success}")
    assert result.accepted is True
    assert result.message == "correct"
    assert result.submission_id is not None
    uuid.UUID(result.submission_id)


def test_submit_incorrect_flag(platform: MockPlatform) -> None:
    result = platform.submit_flag("web-basic", "flag{not_the_answer}")
    assert result.accepted is False
    assert result.message == "incorrect"
    assert result.submission_id is not None
    uuid.UUID(result.submission_id)


def test_correct_flag_is_not_exposed_by_challenge_api(platform: MockPlatform) -> None:
    challenge = platform.get_challenge("web-basic")
    flag = "flag{mock_web_success}"

    for field_name in ("title", "description", "category", "flag_pattern"):
        value = getattr(challenge, field_name) or ""
        assert flag not in str(value)

    for attachment in challenge.attachments:
        assert "expected_flag" not in attachment.name
        assert "expected_flag" not in attachment.reference
        assert attachment.local_path is not None
        assert "expected_flag" not in str(attachment.local_path)
        assert flag not in attachment.local_path.read_text(encoding="utf-8")

    assert flag not in repr(challenge)


def test_close_is_idempotent(platform: MockPlatform) -> None:
    platform.close()
    platform.close()
