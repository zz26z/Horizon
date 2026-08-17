"""Explicit live DeepSeek smoke test. Never run automatically by pytest."""

from __future__ import annotations

import os
import time

from backend.providers.deepseek import DeepSeekProvider


def main() -> int:
    if not os.environ.get("DEEPSEEK_API_KEY"):
        print("DeepSeek key missing")
        return 1

    provider = DeepSeekProvider()
    started = time.monotonic()
    result = provider.generate("Reply with exactly: DEEPSEEK_OK")
    elapsed = time.monotonic() - started
    provider.close()

    print(f"model: {result.model}")
    print(f"latency_ms: {result.latency_ms or 0:.1f}")
    print(f"usage: {result.usage}")
    print(f"output: {result.text}")
    print(f"wall_seconds: {elapsed:.2f}")

    return 0 if result.text and "DEEPSEEK_OK" in result.text else 1


if __name__ == "__main__":
    raise SystemExit(main())
