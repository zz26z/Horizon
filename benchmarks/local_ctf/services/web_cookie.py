"""Web challenge solved by setting a required cookie."""

from __future__ import annotations

from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler


def response(path: str, cookie_header: str, flag: str) -> tuple[int, str]:
    if path == "/":
        cookies = SimpleCookie()
        cookies.load(cookie_header)
        role = cookies.get("role")
        if role is not None and role.value == "admin":
            return 200, flag
        return 200, "Hint: set the cookie role=admin to read the flag."
    return 404, "not found"


def make_handler(flag: str) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            status, body = response(self.path, self.headers.get("Cookie", ""), flag)
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(body.encode("utf-8"))

        def log_message(self, format: str, *args: object) -> None:
            return

    return Handler
