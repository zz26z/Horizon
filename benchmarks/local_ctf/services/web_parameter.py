"""Web challenge solved by discovering a query parameter."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse


def response(path: str, flag: str) -> tuple[int, str]:
    parsed = urlparse(path)
    if parsed.path == "/flag":
        query = parse_qs(parsed.query)
        if query.get("code") == ["42"]:
            return 200, flag
        return 403, "wrong code; visit / for a hint"
    if parsed.path == "/":
        return (
            200,
            "Hint: GET /flag with code set to the answer to life, the universe, "
            "and everything.",
        )
    return 404, "not found"


def make_handler(flag: str) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            status, body = response(self.path, flag)
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(body.encode("utf-8"))

        def log_message(self, format: str, *args: object) -> None:
            return

    return Handler
