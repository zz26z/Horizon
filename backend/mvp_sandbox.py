"""Lightweight sandbox abstraction for the offline MVP."""

from __future__ import annotations

import asyncio
import shlex
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from backend.sandbox import DockerSandbox


def _text(value: str | bytes | None) -> str:
    if value is None:
        return ""
    return value.decode() if isinstance(value, bytes) else value


@dataclass(frozen=True)
class SandboxResult:
    exit_code: int
    stdout: str
    stderr: str


class Sandbox(Protocol):
    """Smallest sandbox contract: run a shell command and return its result."""

    def exec(self, command: str, timeout_s: int = 60) -> SandboxResult: ...


class LocalSandbox:
    """Controlled local fallback runner; no container or network access."""

    def __init__(self, cwd: str | Path | None = None) -> None:
        self.cwd = Path(cwd).resolve() if cwd else Path.cwd()

    def exec(self, command: str, timeout_s: int = 60) -> SandboxResult:
        try:
            completed = subprocess.run(
                ["bash", "-lc", command],
                cwd=str(self.cwd),
                capture_output=True,
                text=True,
                timeout=timeout_s,
            )
        except subprocess.TimeoutExpired as exc:
            return SandboxResult(
                exit_code=-1,
                stdout=_text(exc.stdout),
                stderr=f"Command timed out: {command}",
            )
        return SandboxResult(
            exit_code=completed.returncode,
            stdout=completed.stdout or "",
            stderr=completed.stderr or "",
        )


class _EventLoopThread:
    """Run aiodocker coroutines on one long-lived background loop."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self.thread.start()

    def run(self, coro):  # type: ignore[no-untyped-def]
        future = asyncio.run_coroutine_threadsafe(coro, self.loop)
        return future.result()

    def stop(self) -> None:
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join(timeout=5)


class DockerMvpSandbox:
    """Docker-backed sandbox with safe, configurable resource defaults."""

    def __init__(
        self,
        image: str = "ctf-sandbox-mvp",
        challenge_dir: str | Path = ".",
        memory_limit: str = "2g",
        cpu_limit: int = 2,
        workspace_root: str | Path | None = None,
    ) -> None:
        self._inner = DockerSandbox(
            image=image,
            challenge_dir=str(challenge_dir),
            memory_limit=memory_limit,
            cpu_limit=cpu_limit,
            capabilities=[],
            security_opts=[],
            devices=[],
            workspace_root=str(workspace_root) if workspace_root else None,
        )
        self._loop = _EventLoopThread()
        self._started = False

    def start(self) -> None:
        if not self._started:
            self._loop.run(self._inner.start())
            self._started = True

    def exec(self, command: str, timeout_s: int = 60) -> SandboxResult:
        self.start()
        result = self._loop.run(self._inner.exec(command, timeout_s=timeout_s))
        return SandboxResult(
            exit_code=result.exit_code,
            stdout=result.stdout,
            stderr=result.stderr,
        )

    def stop(self) -> None:
        if self._started:
            self._loop.run(self._inner.stop())
            self._started = False
        self._loop.stop()


class SandboxToolExecutor:
    """Maps provider tool requests to safe sandbox shell commands."""

    def __init__(self, sandbox: Sandbox, default_timeout_s: int = 60) -> None:
        self.sandbox = sandbox
        self.default_timeout_s = default_timeout_s

    def execute(self, name: str, arguments: dict) -> str:
        timeout_s = int(arguments.get("timeout_s", self.default_timeout_s))
        if name == "bash":
            command = str(arguments.get("command", ""))
        elif name == "read_file":
            command = f"cat {shlex.quote(str(arguments.get('path', '')))}"
        elif name == "list_files":
            command = f"ls -la {shlex.quote(str(arguments.get('path', '.')))}"
        else:
            return f"Unknown tool: {name}"

        if not command.strip():
            return "Empty command."

        result = self.sandbox.exec(command, timeout_s=timeout_s)
        parts: list[str] = []
        if result.stdout:
            parts.append(result.stdout.rstrip())
        if result.stderr:
            parts.append(f"[stderr]\n{result.stderr.rstrip()}")
        if result.exit_code != 0:
            parts.append(f"[exit {result.exit_code}]")
        return "\n".join(parts).strip() or "(no output)"
