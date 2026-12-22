"""Correlate requests without recording URLs, payloads or exception text."""

import json
import logging
import time
from uuid import uuid4

from fastapi import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .operations import diagnostic, identifier


def record_failure(scope: Scope, event: dict[str, object]) -> None:
    sink = getattr(scope["app"].state, "diagnostics", None)
    if sink is None:
        logging.getLogger("silora.operations").warning(
            json.dumps({"event": "application_error", **event})
        )
        return
    sink.submit(event)


class AccessAudit:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        status = 500
        started = False
        state = scope.setdefault("state", {})
        state.update(reference=str(uuid4()), started=time.monotonic())

        async def capture(message: Message) -> None:
            nonlocal status, started
            if message["type"] == "http.response.start":
                started = True
                status = message["status"]
                headers = message.setdefault("headers", [])
                headers.append((b"x-request-id", state["reference"].encode()))
                headers.append((b"x-content-type-options", b"nosniff"))
                if not any(k == b"cache-control" for k, _ in headers):
                    headers.append((b"cache-control", b"private, no-store"))
                if status >= 400:
                    event = diagnostic(scope, status, state.pop("failure", None))
                    headers.append((b"x-error-code", event["error_code"].encode()))
                    record_failure(scope, event)
            await send(message)

        try:
            await self.app(scope, receive, capture)
        except Exception as exc:  # noqa: BLE001 - terminal ASGI boundary, never expose application exceptions
            if started:
                record_failure(scope, diagnostic(scope, 500, exc))
                raise RuntimeError("Response stream interrupted") from None
            state["failure"] = exc
            await JSONResponse({"detail": "Internal server error"}, status_code=500)(
                scope, receive, capture
            )
        finally:
            request = Request(scope)
            event_data = {
                "event": "request",
                "operation": getattr(scope.get("route"), "name", "request"),
                "status": status,
                "actor": identifier(state.get("actor")),
                "purpose_id": identifier(request.headers.get("x-purpose-id")),
                "request_id": state["reference"],
                "timestamp": time.time(),
                "duration_ms": round((time.monotonic() - state["started"]) * 1000, 2),
                **{k: identifier(v) for k, v in request.path_params.items() if k.endswith("_id")},
            }
            logging.getLogger("silora.access").info(json.dumps(event_data))
