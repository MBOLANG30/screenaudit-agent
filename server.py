#!/usr/bin/env python3
"""ScreenAudit local server — the reliable live path.

Serves the static UI and proxies one audit request to Nebius Token Factory
using NEBIUS_API_KEY from the server environment, so the key never reaches
the browser. Stdlib only, no dependencies.

    NEBIUS_API_KEY=... python3 server.py        # http://127.0.0.1:8765
    python3 server.py                           # sample mode only; live
                                                # endpoint answers 503 honestly
"""
from __future__ import annotations

import base64
import json
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import audit

ROOT = os.path.dirname(os.path.abspath(__file__))


def handle_audit_request(body: dict) -> tuple[int, dict]:
    """Pure request logic (unit-tested offline). Returns (status, json)."""
    if not os.environ.get("NEBIUS_API_KEY"):
        return 503, {"error": "NEBIUS_API_KEY not set on the server — live "
                              "audits are unavailable until Builder Program "
                              "credits arrive. Sample mode still works, $0 spent."}
    encoded = body.get("image_base64")
    if not isinstance(encoded, str) or not encoded:
        return 400, {"error": "image_base64 is required"}
    try:
        image_bytes = base64.b64decode(encoded, validate=True)
    except Exception:
        return 400, {"error": "image_base64 is not valid base64"}
    mime = body.get("mime") or "image/png"
    if not str(mime).startswith("image/"):
        return 400, {"error": "mime must be an image type"}
    try:
        report = audit.audit_image(image_bytes, mime, context=body.get("context"))
    except SystemExit as exc:  # key vanished between check and call
        return 503, {"error": str(exc)}
    except ValueError as exc:
        return 502, {"error": f"unusable model output: {exc}"}
    except Exception as exc:  # network / API error, surfaced honestly
        return 502, {"error": f"Token Factory call failed: {exc}"}
    return 200, report


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def _json(self, status: int, payload: dict) -> None:
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/api/health":
            self._json(200, {"live": bool(os.environ.get("NEBIUS_API_KEY")),
                             "model": audit.MODEL,
                             "endpoint": audit.BASE_URL})
            return
        super().do_GET()

    def do_POST(self):
        if self.path != "/api/audit":
            self._json(404, {"error": "unknown endpoint"})
            return
        length = int(self.headers.get("Content-Length") or 0)
        if length > audit.MAX_IMAGE_BYTES * 2:
            self._json(413, {"error": "request too large"})
            return
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._json(400, {"error": "body must be JSON"})
            return
        status, payload = handle_audit_request(body)
        self._json(status, payload)

    def log_message(self, *args):  # keep the console clean, never log keys
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8765"))
    live = "live audits enabled" if os.environ.get("NEBIUS_API_KEY") \
        else "no NEBIUS_API_KEY — sample mode only, live endpoint returns 503"
    print(f"ScreenAudit at http://127.0.0.1:{port} ({live})")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
