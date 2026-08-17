"""Offline tests for local web challenge service logic."""

from __future__ import annotations

from benchmarks.local_ctf.services import web_cookie, web_parameter


def test_web_parameter_requires_correct_code() -> None:
    flag = "flag{web_parameter_01}"
    status, body = web_parameter.response("/", flag)
    assert status == 200
    assert "code" in body

    status, body = web_parameter.response("/flag?code=42", flag)
    assert status == 200
    assert body == flag

    status, _ = web_parameter.response("/flag?code=1", flag)
    assert status == 403


def test_web_cookie_requires_admin_role() -> None:
    flag = "flag{web_cookie_01}"
    status, body = web_cookie.response("/", "", flag)
    assert status == 200
    assert "cookie" in body

    status, body = web_cookie.response("/", "role=admin", flag)
    assert status == 200
    assert body == flag
