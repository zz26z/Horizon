# M0 + M1 Development Report

## Git

- branch: `mvp/mock-platform`
- START_COMMIT: `3366d56` (`Switch Codex serviceTier to flex`)
- FINAL_COMMIT: not committed (git user identity is not configured)
- commits created: none (left as a clean working-tree change set for review)

## Changes

### Added files

- `backend/platform/__init__.py`
- `backend/platform/base.py`
- `backend/platform/models.py`
- `backend/platform/mock_platform.py`
- `fixtures/mock_challenges/competition.json`
- `fixtures/mock_challenges/web-basic/challenge.json`
- `fixtures/mock_challenges/web-basic/expected_flag.txt`
- `fixtures/mock_challenges/web-basic/attachments/note.txt`
- `fixtures/mock_challenges/crypto-basic/challenge.json`
- `fixtures/mock_challenges/crypto-basic/expected_flag.txt`
- `fixtures/mock_challenges/crypto-basic/attachments/note.txt`
- `fixtures/mock_challenges/misc-basic/challenge.json`
- `fixtures/mock_challenges/misc-basic/expected_flag.txt`
- `fixtures/mock_challenges/misc-basic/attachments/note.txt`
- `tests/test_mock_platform.py`
- `docs/m0-m1-report.md`

### Modified files

- `backend/models.py` — updated pydantic-ai 2.x model names so the CLI imports cleanly.

### Deleted files

- none

## M0

### uv

- `uv sync`: PASS
  - `uv sync` needed `UV_NO_CACHE=1` in this environment because the default
    `~/.cache/uv` directory is read-only under the sandbox. No dependency
    versions were changed.
- uv version: `0.12.5`

### Python

- `uv run python --version`: `Python 3.14.7`
- `pyproject.toml` requires `>=3.14`, which was respected.

### CLI

- `uv run ctf-solve --help`: PASS
  - Initially failed with
    `ImportError: cannot import name 'OpenAIModel' from 'pydantic_ai.models.openai'`.
  - Installed `pydantic-ai` is `2.31.0`, which renamed the OpenAI model classes.
    Minimal fix: use `OpenAIChatModel` / `OpenAIChatModelSettings` for the
    Azure/Zen chat-completions paths in `backend/models.py`.

### Docker

- Docker Engine: PASS (`29.7.2`, Docker Desktop `4.86.0`)
- `ubuntu:22.04` smoke test: PASS (`DOCKER_OK`)
- Full upstream sandbox build: SKIPPED

Reason: the 16GB development machine is not worth building a full image that
installs SageMath, PyTorch, CADO-NFS, angr, volatility3, and a broad
reverse/forensics toolchain during the M0 baseline stage.

### Sandbox analysis

`backend/sandbox.py` (`DockerSandbox`):

- default `memory_limit`: `16g`
- CPU: `NanoCpus: 2` (2 CPU shares)
- capabilities: `SYS_ADMIN`, `SYS_PTRACE`
- security options: `seccomp=unconfined`
- device mount: `/dev/loop-control`
- host networking helper: `host.docker.internal:host-gateway`
- workspace lifecycle: a host temp dir is created with `tempfile.mkdtemp`,
  mounted at `/challenge/workspace:rw`, and removed in `stop()`.
- read-only mounts: `distfiles` and `metadata.yml` when present.

`sandbox/Dockerfile.sandbox` heavy/failure-prone steps:

- `sagemath` (apt) is a large dependency.
- `torch` (CPU-only) and `keras` are large pip installs.
- `angr`, `volatility3`, and `RsaCtfTool` are heavy Python installs.
- CADO-NFS and flatter compile from source with `-j$(nproc)`.
- podman is installed from an external kubic repo and may fail; the Dockerfile
  explicitly treats podman install failure as non-fatal.
- radare2 and stegseek are built from source.

WSL2 considerations:

- `/dev/loop-control` may not be exposed by Docker Desktop/WSL2.
- `host.docker.internal:host-gateway` depends on Docker Desktop networking.
- nested podman containers and `SYS_ADMIN`/`seccomp=unconfined` are
  privilege-sensitive and are not exercised in this MVP stage.

## M1

### Platform abstraction

- `backend/platform/base.py` defines the synchronous `Platform` ABC with the
  minimal methods:
  `get_competition_info`, `list_challenges`, `get_challenge`,
  `download_attachment`, `get_environment`, `start_environment`,
  `stop_environment`, `submit_flag`, `close`.
- `backend/platform/models.py` defines dataclasses:
  `CompetitionInfo`, `ChallengeSummary`, `Challenge`, `Attachment`,
  `EnvironmentInfo`, `SubmissionResult`.

### Models

- `CompetitionInfo`: `competition_id`, `name`, `flag_pattern`, `metadata`.
- `ChallengeSummary`: `challenge_id`, `title`, `category`, `status`.
- `Challenge`: `challenge_id`, `title`, `description`, `category`,
  `attachments`, `environment`, `flag_pattern`, `metadata` (no flag).
- `Attachment`: `name`, `reference`, `local_path`.
- `EnvironmentInfo`: `status`, `connection_info`, `metadata`.
- `SubmissionResult`: `accepted`, `message`, `submission_id`.

### MockPlatform

- `backend/platform/mock_platform.py` implements `Platform` fully offline from
  local fixture files.
- `MockPlatform(fixture_root=...)` is explicit, so tests do not rely on the
  current working directory.
- Environment state defaults to `stopped`; start/stop update to `running` or
  `stopped`. Connection info uses `mock://<challenge-id>`.
- `submit_flag` compares against `expected_flag.txt`, returns readable
  `message`, and generates a local UUID per submission.
- `download_attachment` copies a fixture attachment into the caller-provided
  target directory and rejects relative traversal, absolute paths, and
  references outside the fixture root.
- `close()` is idempotent.

### Fixtures

- `fixtures/mock_challenges/` contains `web-basic`, `crypto-basic`, and
  `misc-basic`, each with `challenge.json`, `expected_flag.txt`, and an
  `attachments/` directory.
- Flags: `flag{mock_web_success}`, `flag{mock_crypto_success}`,
  `flag{mock_misc_success}`.
- `expected_flag.txt` is only read internally by `submit_flag`; it is never
  returned through `list_challenges`, `get_challenge`, `get_environment`, or
  `download_attachment`.

## Tests

Commands:

```bash
UV_NO_CACHE=1 uv run pytest -q
UV_NO_CACHE=1 uv run ruff check backend/platform tests/test_mock_platform.py backend/models.py
UV_NO_CACHE=1 uv run ty check backend/platform tests/test_mock_platform.py
```

Result:

- pytest: 14 passed, 0 failed, 0 skipped
- ruff: passed
- ty: passed

## Problems

- `uv sync` could not write to the read-only default cache (`~/.cache/uv`).
  Workaround: `UV_NO_CACHE=1 uv sync`. No dependency changes were needed.
- The installed `pydantic-ai` version uses renamed OpenAI model classes.
  Workaround: switched `OpenAIModel`/`OpenAIModelSettings` to
  `OpenAIChatModel`/`OpenAIChatModelSettings`.
- Docker access required escalated permission for `/var/run/docker.sock`.
  Workaround: approved the scoped `docker` command prefix.
- Git user identity is not configured, so no commits were created as
  instructed.

## Next

- M2 / M3 suggestions (not implemented):
  - M2: minimal solver/agent pipeline that consumes `Platform` and
    `MockPlatform`, with candidate flag submission against the local mock.
  - M3: evidence gate / candidate flag handling and a provider abstraction, if
    still required by the MVP scope.
