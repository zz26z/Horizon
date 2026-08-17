# Local MVP Development Report

## Git

- branch: `mvp/mock-platform`
- starting commit: `9884065 docs: record m0 m1 validation results`
- working tree status: clean after the report commit
- new commits:
  - `1b097c0 feat: add deterministic challenge classifier`
  - `a1d09d6 feat: add offline single solver flow`
  - `44f3689 feat: add lightweight mvp sandbox`
  - `ae11ca6 feat: add minimal challenge skills`
  - `6bcb65f feat: add evidence gated flag candidates`
  - `df5ed42 feat: add mock confirmation flow`
  - `e6eb2b1 feat: add offline end-to-end mock challenge flow`

## Added files

- `backend/classifier.py`
- `backend/confirmation.py`
- `backend/mvp_solver.py`
- `backend/mvp_sandbox.py`
- `backend/mvp_runner.py`
- `backend/providers/__init__.py`
- `backend/providers/base.py`
- `backend/providers/stub.py`
- `backend/skills/__init__.py`
- `backend/skills/loader.py`
- `backend/evidence/__init__.py`
- `backend/evidence/store.py`
- `backend/evidence/gate.py`
- `skills/general/SKILL.md`
- `skills/web/SKILL.md`
- `skills/crypto/SKILL.md`
- `skills/misc/SKILL.md`
- `sandbox/Dockerfile.mvp`
- `tests/test_classifier.py`
- `tests/test_mvp_solver.py`
- `tests/test_mvp_sandbox.py`
- `tests/test_skills.py`
- `tests/test_evidence.py`
- `tests/test_confirmation.py`
- `tests/test_mvp_e2e.py`
- `docs/local-mvp-report.md`

## Modified files

- `backend/sandbox.py` — added configurable CPU, capabilities, security options,
  devices, and persistent workspace root while preserving old defaults.

## Deleted files

- none

## M2 — Challenge Classifier

- status: PASS
- `backend/classifier.py` provides `Classification` and `classify_challenge`.
- Trusted platform categories win; otherwise deterministic title/description/
  attachment-suffix rules classify web/crypto/misc, falling back to `general`.
- No LLM and no network access.
- Tests: web, crypto, misc, general routing all pass.

## M3 — Provider / StubProvider / Single Solver

- status: PASS
- `backend/providers/base.py` defines the minimal `Provider` contract plus
  `ProviderResponse` and `ProviderToolCall`.
- `backend/providers/stub.py` provides a fully offline scripted `StubProvider`.
- `backend/mvp_solver.py` implements the deterministic single solver loop:
  provider turn -> tool decision -> tool execution -> observation -> repeat.
- No streaming, retries, failover, or cost accounting were introduced.
- Tests cover StubProvider and the basic solver flow.

## M4 — Lightweight Sandbox

- status: PASS
- Docker image: `ctf-sandbox-mvp` built successfully from
  `sandbox/Dockerfile.mvp`.
- Docker smoke test: PASS (`M4_SANDBOX_OK` through `DockerMvpSandbox`).
- resource settings: memory `2g`, CPU `2`, no `privileged`, no `SYS_ADMIN`,
  no `/dev/loop-control`, no `seccomp=unconfined`.
- `backend/mvp_sandbox.py` provides a `Sandbox` protocol, `LocalSandbox`
  (controlled local fallback), `DockerMvpSandbox`, and `SandboxToolExecutor`.
- `backend/sandbox.py` was extended minimally for safe, configurable resource
  defaults and optional persistent workspace root.
- Full upstream sandbox image remains SKIPPED.
- pwntools is omitted from the MVP image to keep it light; it can be added later
  if binary/pwn tooling becomes necessary.

## M5 — Skills

- status: PASS
- `backend/skills/loader.py` routes by category and falls back to `general`.
- Project-owned minimal skills exist for general, web, crypto, and misc.
- Tests cover web/crypto/misc/general routing and unknown-category fallback.

## M6 — Evidence Gate

- status: PASS
- `backend/evidence/store.py` records tool observations and dedupes seen flags.
- `backend/evidence/gate.py` extracts candidate flags, rejects placeholders,
  duplicates, and any flag not present in tool output.
- Tests cover real evidence acceptance, hallucinated rejection, duplicate
  rejection, and placeholder rejection.

## M7 — Confirmation

- status: PASS
- `backend/confirmation.py` implements `ConfirmationPolicy` with `auto_accept`,
  `auto_reject`, `manual` (safe default), and optional `interactive`.
- Default `manual` never submits.
- Tests cover accept and reject paths.

## M8 — Trace

- status: PASS
- Reused the existing `backend/tracing.SolverTracer` JSONL tracer.
- The runner records challenge loaded, classification, skill loaded, provider
  turns, tool calls/results, candidate flag, evidence result, confirmation
  result, and mock submission result.

## E2E

Complete offline chain verified:

```text
MockPlatform -> Challenge -> Classifier -> Skill ->
Solver -> Tool -> Evidence -> Confirmation ->
Mock Submit -> Trace
```

- Full `web-basic` success test: PASS.
  The accepted flag is produced by a local tool output (fixture artifact), not
  read from the Challenge API.
- Hallucination test: PASS.
  A provider claim of `flag{fake_hallucinated}` without matching tool output is
  rejected by the Evidence Gate and Mock submit is never called.

## Tests

Command:

```bash
UV_NO_CACHE=1 uv run pytest -q
```

Result:

- passed: 36
- failed: 0
- skipped: 0

Quality:

```bash
UV_NO_CACHE=1 uv run ruff check <mvp scope>
UV_NO_CACHE=1 uv run ty check <mvp scope>
```

- ruff: passed
- ty: passed

## Problems

- `uv sync` still requires `UV_NO_CACHE=1` because `~/.cache/uv` is read-only in
  the sandbox. No dependency versions were changed.
- Git writes to `.git` require escalated permission in this sandbox; commits were
  made with scoped approval and no history was rewritten.
- Docker access requires escalated permission for the local Docker socket.
- The MVP image build took roughly 8 minutes but completed successfully.
- pwntools was intentionally left out of the lightweight MVP image to avoid a
  large dependency tree.

## Next

- Optional later work only: add pwntools or heavier tools if pwn/binary
  categories are reintroduced; otherwise keep the local MVP single-challenge,
  single-provider, single-sandbox scope.
