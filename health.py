"""Tiny health-check HTTP server used by both watchers.

Runs in a daemon thread so the polling loop is never blocked. Exposes
`GET /` and `GET /health`, returning a small JSON document describing the
service and when its main loop last ticked. Uses stdlib only — no new deps.
"""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, Dict, Optional


class _State:
    service: str = ""
    started_at: Optional[float] = None
    last_activity: Optional[float] = None
    extra: Dict[str, Any] = {}


_state = _State()


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 (stdlib API)
        if self.path not in ("/", "/health"):
            self.send_error(404)
            return

        now = time.time()
        payload: Dict[str, Any] = {
            "status": "ok",
            "service": _state.service,
            "started_at": _state.started_at,
            "last_activity": _state.last_activity,
            "uptime_seconds": (now - _state.started_at) if _state.started_at else None,
            "seconds_since_last_tick": (
                (now - _state.last_activity) if _state.last_activity else None
            ),
        }
        payload.update(_state.extra)

        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # Silence default per-request logging — the watcher's own output is loud enough.
        return


def start(service: str, port: int, *, host: str = "0.0.0.0") -> bool:
    """Start the health server in a background thread.

    Returns True on success, False if the port was already in use. A failed
    start never raises — the watcher should keep running either way.
    """
    _state.service = service
    _state.started_at = time.time()
    try:
        server = HTTPServer((host, port), _Handler)
    except OSError as exc:
        print(f"Health server for {service} could not bind {host}:{port} ({exc}); continuing without it.")
        return False

    thread = threading.Thread(
        target=server.serve_forever,
        daemon=True,
        name=f"health-{service}-{port}",
    )
    thread.start()
    print(f"Health server for {service} listening on {host}:{port}")
    return True


def touch(**extra: Any) -> None:
    """Call once per main-loop iteration to record liveness + free-form metrics."""
    _state.last_activity = time.time()
    if extra:
        _state.extra.update(extra)
