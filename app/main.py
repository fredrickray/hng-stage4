#!/usr/bin/env python3
import json
import os
import random
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer


START_TIME = time.time()
MODE = os.getenv("MODE", "stable").strip().lower()
APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
APP_PORT = int(os.getenv("APP_PORT", "3000"))

CHAOS_STATE = {
    "mode": None,
    "duration": 0,
    "rate": 0.0,
}


def json_response(handler: BaseHTTPRequestHandler, status: int, payload: dict) -> None:
    body = json.dumps(payload).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(body)))
    if MODE == "canary":
        handler.send_header("X-Mode", "canary")
    handler.end_headers()
    handler.wfile.write(body)


def maybe_apply_chaos() -> tuple[bool, dict]:
    if MODE != "canary":
        return False, {}
    if CHAOS_STATE["mode"] == "slow":
        time.sleep(max(0, int(CHAOS_STATE["duration"])))
        return False, {}
    if CHAOS_STATE["mode"] == "error":
        rate = float(CHAOS_STATE["rate"])
        if random.random() < rate:
            return True, {"error": "chaos induced failure", "mode": "error"}
    return False, {}


class Handler(BaseHTTPRequestHandler):
    def _read_json(self) -> dict:
        content_len = int(self.headers.get("Content-Length", "0"))
        if content_len <= 0:
            return {}
        raw = self.rfile.read(content_len)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        should_fail, payload = maybe_apply_chaos()
        if should_fail:
            json_response(self, 500, payload)
            return

        if self.path == "/":
            json_response(
                self,
                200,
                {
                    "message": "Welcome to SwiftDeploy service",
                    "mode": MODE,
                    "version": APP_VERSION,
                    "server_timestamp": datetime.now(timezone.utc).isoformat(),
                },
            )
            return

        if self.path == "/healthz":
            json_response(
                self,
                200,
                {
                    "status": "ok",
                    "mode": MODE,
                    "version": APP_VERSION,
                    "uptime_seconds": int(time.time() - START_TIME),
                },
            )
            return

        json_response(self, 404, {"error": "not found"})

    def do_POST(self) -> None:
        if self.path != "/chaos":
            json_response(self, 404, {"error": "not found"})
            return

        if MODE != "canary":
            json_response(
                self,
                403,
                {"error": "chaos endpoint only active in canary mode"},
            )
            return

        try:
            payload = self._read_json()
        except Exception:
            json_response(self, 400, {"error": "invalid json payload"})
            return

        mode = payload.get("mode")
        if mode == "slow":
            CHAOS_STATE["mode"] = "slow"
            CHAOS_STATE["duration"] = int(payload.get("duration", 1))
            CHAOS_STATE["rate"] = 0.0
            json_response(self, 200, {"status": "chaos enabled", "mode": "slow"})
            return
        if mode == "error":
            CHAOS_STATE["mode"] = "error"
            CHAOS_STATE["rate"] = float(payload.get("rate", 0.5))
            CHAOS_STATE["duration"] = 0
            json_response(self, 200, {"status": "chaos enabled", "mode": "error"})
            return
        if mode == "recover":
            CHAOS_STATE["mode"] = None
            CHAOS_STATE["rate"] = 0.0
            CHAOS_STATE["duration"] = 0
            json_response(self, 200, {"status": "chaos disabled", "mode": "recover"})
            return

        json_response(self, 400, {"error": "mode must be slow, error, or recover"})

    def log_message(self, fmt: str, *args) -> None:
        return


if __name__ == "__main__":
    httpd = HTTPServer(("0.0.0.0", APP_PORT), Handler)
    httpd.serve_forever()
