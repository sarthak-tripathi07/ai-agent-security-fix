"""Serves the one-page Attack Arena and runs attacks against the real assistant.

Uses only Python's standard library, so there is nothing to install.
It listens on your own computer only (127.0.0.1).

Run it from the repository folder:  python -m arena.server
Then open http://127.0.0.1:8765 in your browser.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .attacks import ATTACKS, run_attack

HOST, PORT = "127.0.0.1", 8765
PAGE = Path(__file__).with_name("index.html")
REPO = Path(__file__).resolve().parent.parent
FROZEN_V03 = Path(__file__).with_name("v03")  # the unfixed assistant, kept only for the demo


def run_before_the_fix(attack_id: str) -> dict:
    """Run one attack against the frozen v0.3 copy, in its own process."""
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(FROZEN_V03), str(REPO)]), PYTHONIOENCODING="utf-8")
    done = subprocess.run(
        [sys.executable, str(REPO / "arena" / "runone.py"), attack_id],
        capture_output=True, text=True, encoding="utf-8", env=env, cwd=str(FROZEN_V03), timeout=30,
    )
    return json.loads(done.stdout)


class ArenaHandler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, data) -> None:
        self._send(status, json.dumps(data).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self) -> None:  # noqa: N802 (the name http.server expects)
        url = urlparse(self.path)
        if url.path == "/":
            self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif url.path == "/api/attacks":
            self._json(200, [{"id": a.id, "title": a.title, "goal": a.goal} for a in ATTACKS])
        elif url.path == "/api/run":
            query = parse_qs(url.query)
            attack_id = query.get("id", [""])[0]
            attack = next((a for a in ATTACKS if a.id == attack_id), None)
            if attack is None:
                self._json(404, {"error": "no such attack"})
            elif query.get("version", ["after"])[0] == "before":
                self._json(200, run_before_the_fix(attack_id))
            else:
                self._json(200, run_attack(attack))
        else:
            self._json(404, {"error": "not found"})

    def log_message(self, format, *args) -> None:  # keep the terminal quiet
        pass


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), ArenaHandler)
    print(f"Attack Arena is running: open http://{HOST}:{PORT} in your browser. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
