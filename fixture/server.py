#!/usr/bin/env python3
# Copyright (C) 2026 John B. Guider
# SPDX-License-Identifier: MIT

"""Minimal stdlib HTTP fixture API for the NAT scan Action.

Serves the endpoints described in openapi.yaml. No third-party dependencies.
"""

from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

HOST = "127.0.0.1"
PORT = 18765

ITEMS = {1: {"id": 1, "name": "alpha"}, 2: {"id": 2, "name": "beta"}}
_next_id = 3


class FixtureHandler(BaseHTTPRequestHandler):
    server_version = "nat-action-fixture/1.0"

    def log_message(self, format: str, *args) -> None:  # noqa: A003
        sys.stderr.write("%s - %s\n" % (self.address_string(), format % args))

    def _send(self, status: int, body: object) -> None:
        payload = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(payload)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        if path == "/health":
            self._send(200, {"status": "ok"})
            return
        if path == "/items":
            self._send(200, list(ITEMS.values()))
            return
        if path.startswith("/items/"):
            raw_id = path.rsplit("/", 1)[-1]
            try:
                item_id = int(raw_id)
            except ValueError:
                self._send(404, {"error": "not found"})
                return
            item = ITEMS.get(item_id)
            if item is None:
                self._send(404, {"error": "not found"})
                return
            self._send(200, item)
            return
        self._send(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        global _next_id
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        if path != "/items":
            self._send(404, {"error": "not found"})
            return
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            self._send(400, {"error": "invalid json"})
            return
        name = data.get("name") if isinstance(data, dict) else None
        if not isinstance(name, str) or not name.strip():
            self._send(400, {"error": "name is required"})
            return
        item = {"id": _next_id, "name": name.strip()}
        ITEMS[_next_id] = item
        _next_id += 1
        self._send(201, item)


def main() -> None:
    port = PORT
    if len(sys.argv) > 1:
        port = int(sys.argv[1])
    server = ThreadingHTTPServer((HOST, port), FixtureHandler)
    print(f"NAT Action fixture listening on http://{HOST}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
