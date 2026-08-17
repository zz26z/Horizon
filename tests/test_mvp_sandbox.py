"""Tests for the lightweight MVP sandbox abstraction."""

from __future__ import annotations

from pathlib import Path

from backend.mvp_sandbox import LocalSandbox, SandboxToolExecutor


def test_local_sandbox_echo() -> None:
    sandbox = LocalSandbox()
    result = sandbox.exec("echo M4_SANDBOX_OK")
    assert result.exit_code == 0
    assert "M4_SANDBOX_OK" in result.stdout


def test_sandbox_tool_executor_bash(tmp_path: Path) -> None:
    executor = SandboxToolExecutor(LocalSandbox(cwd=tmp_path))
    output = executor.execute("bash", {"command": "echo M4_SANDBOX_OK"})
    assert "M4_SANDBOX_OK" in output


def test_sandbox_tool_executor_rejects_unknown_tool() -> None:
    executor = SandboxToolExecutor(LocalSandbox())
    output = executor.execute("unsafe_network_tool", {})
    assert output == "Unknown tool: unsafe_network_tool"


def test_sandbox_tool_executor_read_file(tmp_path: Path) -> None:
    (tmp_path / "note.txt").write_text("local artifact", encoding="utf-8")
    executor = SandboxToolExecutor(LocalSandbox(cwd=tmp_path))
    output = executor.execute("read_file", {"path": "note.txt"})
    assert "local artifact" in output
