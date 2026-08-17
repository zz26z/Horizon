"""Local-only web challenge services."""

from __future__ import annotations

import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from benchmarks.local_ctf.services import web_cookie, web_parameter


def start_web_service(
    service_name: str,
    case_dir: str | Path,
    port: int,
) -> tuple[ThreadingHTTPServer, threading.Thread]:
    case_dir = Path(case_dir)
    flag = (case_dir / "private" / "expected_flag.txt").read_text(encoding="utf-8").strip()

    if service_name == "web-parameter-01":
        handler = web_parameter.make_handler(flag)
    elif service_name == "web-cookie-01":
        handler = web_cookie.make_handler(flag)
    else:
        raise ValueError(f"unknown web service: {service_name}")

    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread
