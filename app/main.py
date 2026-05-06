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

REQUEST_COUNTS: dict[tuple[str, str, str], int] = {}
REQUEST_DURATIONS: list[float] = []
HISTOGRAM_BUCKETS = [0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]


def json_response(handler: BaseHTTPRequestHandler, status: int, payload: dict) -> None:
    body = json.dumps(payload).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(body)))
    if MODE == "canary":
        handler.send_header("X-Mode", "canary")
    handler.end_headers()
    handler.wfile.write(body)


def record_metrics(method: str, path: str, status_code: int, duration_s: float) -> None:
    key = (method, path, str(status_code))
    REQUEST_COUNTS[key] = REQUEST_COUNTS.get(key, 0) + 1
    REQUEST_DURATIONS.append(max(0.0, duration_s))


def chaos_value() -> int:
    if CHAOS_STATE["mode"] == "slow":
        return 1
    if CHAOS_STATE["mode"] == "error":
        return 2
    return 0


def prometheus_metrics() -> str:
    lines: list[str] = []
    lines.append("# HELP http_requests_total Total HTTP requests by method, path and status.")
    lines.append("# TYPE http_requests_total counter")
    for (method, path, status), value in sorted(REQUEST_COUNTS.items()):
        lines.append(f'http_requests_total{{method="{method}",path="{path}",status_code="{status}"}} {value}')

    lines.append("# HELP http_request_duration_seconds HTTP request latency histogram.")
    lines.append("# TYPE http_request_duration_seconds histogram")
    durations = REQUEST_DURATIONS[:]
    total_count = len(durations)
    total_sum = sum(durations)
    for bucket in HISTOGRAM_BUCKETS:
        count = sum(1 for d in durations if d <= bucket)
        lines.append(f'http_request_duration_seconds_bucket{{le="{bucket}"}} {count}')
    lines.append(f'http_request_duration_seconds_bucket{{le="+Inf"}} {total_count}')
    lines.append(f"http_request_duration_seconds_sum {total_sum}")
    lines.append(f"http_request_duration_seconds_count {total_count}")

    lines.append("# HELP app_uptime_seconds Process uptime in seconds.")
    lines.append("# TYPE app_uptime_seconds gauge")
    lines.append(f"app_uptime_seconds {int(time.time() - START_TIME)}")

    lines.append("# HELP app_mode App mode gauge (0=stable, 1=canary).")
    lines.append("# TYPE app_mode gauge")
    lines.append(f"app_mode {1 if MODE == 'canary' else 0}")

    lines.append("# HELP chaos_active Chaos state gauge (0=none, 1=slow, 2=error).")
    lines.append("# TYPE chaos_active gauge")
    lines.append(f"chaos_active {chaos_value()}")

    return "\n".join(lines) + "\n"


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
        start = time.time()
        status_code = 200
        should_fail, payload = maybe_apply_chaos()
        if should_fail:
            status_code = 500
            json_response(self, status_code, payload)
            record_metrics("GET", self.path, status_code, time.time() - start)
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
            record_metrics("GET", self.path, status_code, time.time() - start)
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
            record_metrics("GET", self.path, status_code, time.time() - start)
            return

        if self.path == "/metrics":
            output = prometheus_metrics().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4")
            self.send_header("Content-Length", str(len(output)))
            if MODE == "canary":
                self.send_header("X-Mode", "canary")
            self.end_headers()
            self.wfile.write(output)
            record_metrics("GET", self.path, 200, time.time() - start)
            return

        status_code = 404
        json_response(self, status_code, {"error": "not found"})
        record_metrics("GET", self.path, status_code, time.time() - start)

    def do_POST(self) -> None:
        start = time.time()
        if self.path != "/chaos":
            json_response(self, 404, {"error": "not found"})
            record_metrics("POST", self.path, 404, time.time() - start)
            return

        if MODE != "canary":
            json_response(
                self,
                403,
                {"error": "chaos endpoint only active in canary mode"},
            )
            record_metrics("POST", self.path, 403, time.time() - start)
            return

        try:
            payload = self._read_json()
        except Exception:
            json_response(self, 400, {"error": "invalid json payload"})
            record_metrics("POST", self.path, 400, time.time() - start)
            return

        mode = payload.get("mode")
        if mode == "slow":
            CHAOS_STATE["mode"] = "slow"
            CHAOS_STATE["duration"] = int(payload.get("duration", 1))
            CHAOS_STATE["rate"] = 0.0
            json_response(self, 200, {"status": "chaos enabled", "mode": "slow"})
            record_metrics("POST", self.path, 200, time.time() - start)
            return
        if mode == "error":
            CHAOS_STATE["mode"] = "error"
            CHAOS_STATE["rate"] = float(payload.get("rate", 0.5))
            CHAOS_STATE["duration"] = 0
            json_response(self, 200, {"status": "chaos enabled", "mode": "error"})
            record_metrics("POST", self.path, 200, time.time() - start)
            return
        if mode == "recover":
            CHAOS_STATE["mode"] = None
            CHAOS_STATE["rate"] = 0.0
            CHAOS_STATE["duration"] = 0
            json_response(self, 200, {"status": "chaos disabled", "mode": "recover"})
            record_metrics("POST", self.path, 200, time.time() - start)
            return

        json_response(self, 400, {"error": "mode must be slow, error, or recover"})
        record_metrics("POST", self.path, 400, time.time() - start)

    def log_message(self, fmt: str, *args) -> None:
        return


if __name__ == "__main__":
    httpd = HTTPServer(("0.0.0.0", APP_PORT), Handler)
    httpd.serve_forever()
