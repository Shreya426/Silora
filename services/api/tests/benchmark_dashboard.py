"""Repeatable loopback benchmark with a controlled 20 ms per upstream call."""

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from math import ceil
from threading import Thread
from uuid import UUID

from fastapi.testclient import TestClient

from app.config import Settings

Settings.model_config["env_file"] = None
from app.auth import Identity, current_user
from app.main import create_app

ACTOR = UUID(int=3)
TARGET = UUID(int=4)


class Fixture(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_GET(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        time.sleep(0.020)
        assert self.headers.get("authorization") == "Bearer synthetic"
        data = []
        if "workspace_memberships" in self.path:
            data = [
                {
                    "workspace_id": str(TARGET),
                    "user_id": str(ACTOR),
                    "role": "owner",
                    "active": True,
                }
            ]
        if "dashboard_overview" in self.path:
            data = {
                "metrics": {"active": 0, "statuses": {}, "priorities": {}, "amounts": {}},
                "recent_cases": [],
                "activity": [],
            }
        if "case_metrics" in self.path:
            data = {"active": 0, "statuses": {}, "priorities": {}, "amounts": {}}
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_POST = do_GET


def main():
    logging.disable(logging.CRITICAL)
    with ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        app = create_app(
            Settings.model_validate(
                {
                    "supabase_url": f"http://127.0.0.1:{server.server_port}",
                    "supabase_publishable_key": "sb_publishable_synthetic",
                }
            )
        )
        app.dependency_overrides[current_user] = lambda: Identity.model_validate(
            {"user_id": ACTOR, "token": "synthetic"}
        )
        with TestClient(app) as client:

            def measure(_: int) -> float:
                start = time.perf_counter()
                response = client.get(f"/api/v1/workspaces/{TARGET}/dashboard")
                assert response.status_code == 200, response.status_code
                return (time.perf_counter() - start) * 1000

            print("cold_ms", round(measure(0), 1), flush=True)
            for workers in (1, 6):
                with ThreadPoolExecutor(workers) as pool:
                    times = sorted(pool.map(measure, range(12 if workers == 1 else 36)))
                print(
                    "clients",
                    workers,
                    "samples",
                    len(times),
                    "p50 p95 p99",
                    [round(times[ceil(p * len(times)) - 1], 1) for p in (0.5, 0.95, 0.99)],
                    flush=True,
                )
        server.shutdown()


if __name__ == "__main__":
    main()
