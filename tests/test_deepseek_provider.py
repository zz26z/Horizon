"""Offline DeepSeekProvider tests using a mocked HTTP transport."""

from __future__ import annotations

import json

import httpx
import pytest

from backend.providers.deepseek import DeepSeekProvider, DeepSeekProviderError


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def _ok_response(content: str, usage: dict | None = None) -> httpx.Response:
    body = {
        "choices": [
            {
                "message": {"content": content},
                "finish_reason": "stop",
            }
        ],
        "usage": usage
        or {
            "prompt_tokens": 10,
            "completion_tokens": 5,
            "total_tokens": 15,
            "prompt_cache_hit_tokens": 3,
        },
    }
    return httpx.Response(200, json=body)


def test_normal_response_parses_usage_and_final_claim() -> None:
    provider = DeepSeekProvider(
        api_key="test-key",
        client=_client(
            lambda request: _ok_response('{"action":"final","claim":"flag{ok}"}')
        ),
    )
    result = provider.generate("solve this")
    assert result.text == "flag{ok}"
    assert result.tool_call is None
    assert result.usage is not None
    assert result.usage["input_tokens"] == 10
    assert result.usage["output_tokens"] == 5
    assert result.usage["cached_input_tokens"] == 3
    assert result.model == "deepseek-v4-flash"
    assert result.finish_reason == "stop"
    assert result.latency_ms is not None


def test_tool_call_response_parses_arguments() -> None:
    provider = DeepSeekProvider(
        api_key="test-key",
        client=_client(
            lambda request: _ok_response(
                json.dumps(
                    {
                        "action": "tool",
                        "tool": "bash",
                        "arguments": {"command": "echo hi"},
                    }
                )
            )
        ),
    )
    result = provider.generate("solve this")
    assert result.text is None
    assert result.tool_call is not None
    assert result.tool_call.name == "bash"
    assert result.tool_call.arguments == {"command": "echo hi"}


def test_401_fails_immediately_without_retry() -> None:
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(401, text="unauthorized")

    provider = DeepSeekProvider(api_key="test-key", client=_client(handler))
    with pytest.raises(DeepSeekProviderError) as exc_info:
        provider.generate("solve this")
    assert exc_info.value.status == 401
    assert exc_info.value.attempts == 1
    assert len(calls) == 1


def test_429_retries_then_succeeds() -> None:
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(429, text="slow down")
        return _ok_response('{"action":"final","claim":"flag{ok}"}')

    provider = DeepSeekProvider(
        api_key="test-key",
        client=_client(handler),
        max_retries=2,
        backoff_s=0,
    )
    result = provider.generate("solve this")
    assert result.text == "flag{ok}"
    assert len(calls) == 2


def test_timeout_retry_limit_is_enforced() -> None:
    def handler(request):
        raise httpx.TimeoutException("timed out", request=request)

    provider = DeepSeekProvider(
        api_key="test-key",
        client=_client(handler),
        max_retries=2,
        backoff_s=0,
    )
    with pytest.raises(DeepSeekProviderError) as exc_info:
        provider.generate("solve this")
    assert exc_info.value.error_type == "timeout"
    assert exc_info.value.attempts == 3
