import asyncio
import json
from uuid import UUID

import httpx
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.repositories.transport import BorrowedTransport
from app.services.operations import Diagnostics


def test_unexpected_error_is_private_and_correlated(monkeypatch):
    app = create_app(Settings())
    events = []
    monkeypatch.setattr(app.state.diagnostics, "submit", events.append)

    @app.get("/boom")
    def boom(request: Request):
        request.state.actor = UUID(int=8)
        raise RuntimeError("private SQL password screenshot")

    @app.get("/rejected")
    def rejected():
        raise HTTPException(503, "private SQL")

    with TestClient(app) as client:
        for path in ("/boom", "/rejected", "/api/v1/me", "/ready"):
            r = client.get(
                path + "?token=private",
                headers={"Origin": "http://localhost:3000", "X-Request-ID": "private"},
            )
            e = events[-1]
            assert (
                e["reference_id"] == r.headers["X-Request-ID"] and r.status_code == e["http_status"]
            )
            assert r.headers["X-Error-Code"] == e["error_code"]
            assert "private" not in r.text + json.dumps(e)
            assert "x-request-id" in r.headers["access-control-expose-headers"].lower()
        assert (
            events[0]["user_id"] == str(UUID(int=8)) and events[0]["error_type"] == "RuntimeError"
        )
        assert events[1]["user_id"] is None and events[2]["error_code"] == "unauthenticated"
        assert len({e["reference_id"] for e in events}) == 4


def test_delivery_and_failure():
    async def check():
        seen = []

        async def reply(request):
            seen.append(request.content)
            return httpx.Response(503 if len(seen) == 1 else 204)

        sink = Diagnostics(Settings())
        sink.client = httpx.AsyncClient(
            base_url="https://example.invalid/", transport=httpx.MockTransport(reply)
        )
        task = asyncio.create_task(sink.deliver())
        sink.submit({"reference_id": "test", "http_status": 500})
        await sink.stop(task)
        assert len(seen) == 2 and seen[0] == seen[1] and sink.dropped == 0
        sink.client = httpx.AsyncClient(
            base_url="https://example.invalid/",
            transport=httpx.MockTransport(lambda _: httpx.Response(403)),
        )
        task = asyncio.create_task(sink.deliver())
        sink.submit({"reference_id": "failed", "http_status": 500})
        await sink.stop(task)
        assert sink.dropped == 1

    asyncio.run(check())


def test_shared_sockets_isolate_sessions():
    def handle(request):
        assert "cookie" not in request.headers
        return httpx.Response(
            200, headers={"set-cookie": "session=private"}, text=request.headers["authorization"]
        )

    transport = BorrowedTransport(httpx.MockTransport(handle))
    for user in ("first", "second"):
        with httpx.Client(transport=transport) as client:
            assert (
                client.get("https://example.invalid/", headers={"authorization": user}).text == user
            )


def test_bounded_writes(monkeypatch):
    app = create_app(Settings())
    events = []
    monkeypatch.setattr(app.state.diagnostics, "submit", events.append)
    with TestClient(app) as client:
        for _ in range(90):
            assert client.post("/api/v1/render-failure", json={}).status_code == 401
        blocked = client.post("/api/v1/render-failure", json={})
        assert blocked.status_code == 429 and blocked.headers["retry-after"] == "60"
        assert events[-1]["error_code"] == "rate_limit"
