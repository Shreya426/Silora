"""Bounded, non-blocking diagnostic delivery. Only controlled fields cross the boundary."""

import asyncio
import json
import logging
import re
import time
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import httpx
from starlette.types import Scope

from app.config import Settings
from app.repositories.database_status import database_status

logger = logging.getLogger("silora.operations")
STATEMENTS = {
    "unexpected": "Unhandled application exception",
    "validation": "Request failed validation",
    "unauthenticated": "Authentication failed or session expired",
    "forbidden": "Access denied",
    "not_found": "Resource not available",
    "method": "Unsupported HTTP method",
    "conflict": "Version conflict or duplicate operation",
    "too_large": "Request size or framing rejected",
    "rate_limit": "Request limit exceeded",
    "timeout": "Dependency timed out",
    "unavailable": "Required service unavailable",
    "database": "Database operation failed",
    "storage": "Private object storage operation failed",
    "integrity": "Evidence integrity check failed",
    "client": "Request rejected",
    "provider": "Synthetic provider output unavailable or rejected",
    "render": "Application view failed to render",
}
CODES = {
    400: "validation",
    401: "unauthenticated",
    403: "forbidden",
    404: "not_found",
    405: "method",
    409: "conflict",
    413: "too_large",
    422: "validation",
    429: "rate_limit",
    502: "integrity",
    503: "unavailable",
    504: "timeout",
}


def identifier(value: object) -> str | None:
    try:
        return str(UUID(str(value)))
    except ValueError:
        return None


def label(value: str) -> str:
    return value if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,95}", value) else "unknown"


def diagnostic(scope: Scope, status: int, exc: Exception | None) -> dict[str, Any]:
    state = scope["state"]
    params = scope.get("path_params", {})
    route = scope.get("route")
    operation = label(getattr(route, "name", "request"))
    module = "app"
    function = operation
    line = 0
    code = CODES.get(status, "unexpected" if status >= 500 else "client")
    error_type = "RequestRejected"
    if exc:
        error_type = label(type(exc).__name__)
        frame = exc.__traceback__
        while frame:
            name = str(frame.tb_frame.f_globals.get("__name__", ""))
            if name.startswith("app.") and re.fullmatch(r"[A-Za-z0-9_.]{1,160}", name):
                module = name
                function = label(frame.tb_frame.f_code.co_name)
                line = frame.tb_lineno
            frame = frame.tb_next
        cause = exc.__cause__ or exc.__context__
        if status >= 500 and cause:
            error_type = label(type(cause).__name__)
        if isinstance(exc, (TimeoutError, httpx.TimeoutException)) or isinstance(
            cause, (TimeoutError, httpx.TimeoutException)
        ):
            code = "timeout"
        elif status >= 500 and module.endswith(".postgrest"):
            code = "database"
        elif status == 503 and module.endswith(".storage"):
            code = "storage"
    return {
        "reference_id": state["reference"],
        "occurred_at": datetime.now(UTC).isoformat(),
        "user_id": identifier(state.get("actor")),
        "workspace_id": identifier(params.get("workspace_id")),
        "case_id": identifier(params.get("case_id")),
        "source": "api",
        "operation": operation,
        "function_name": function,
        "module_name": module,
        "line_number": line,
        "error_type": error_type,
        "error_code": code,
        "error_statement": f"{error_type} · {STATEMENTS[code]} in {function}",
        "http_status": status,
        "duration_ms": int((time.monotonic() - state["started"]) * 1000),
    }


class Diagnostics:
    def __init__(self, settings: Settings):
        self.key = settings.supabase_secret_key
        self.base = (
            str(settings.supabase_url).rstrip("/") + "/rest/v1/rpc/"
            if settings.supabase_url
            else ""
        )
        self.queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=256)
        self.client: httpx.AsyncClient | None = None
        self.dropped = 0

    def submit(self, event: dict[str, Any]) -> None:
        logger.log(
            logging.ERROR if event["http_status"] >= 500 else logging.WARNING,
            json.dumps({"event": "application_error", **event}),
        )
        if not self.client:
            return
        try:
            if event["http_status"] < 500 and self.queue.qsize() >= 192:
                raise asyncio.QueueFull
            self.queue.put_nowait(event)
        except asyncio.QueueFull:
            self.dropped += 1
            logger.error(json.dumps({"event": "diagnostic_queue_full", "dropped": self.dropped}))

    async def ready(self) -> bool:
        if not self.client:
            return False
        try:
            response = await self.client.post("operations_ready", json={})
            return response.is_success and response.json() is True
        except (httpx.HTTPError, ValueError):
            return False

    async def deliver(self) -> None:
        assert self.client
        while True:
            event = await self.queue.get()
            status: dict[str, str | int] = {}
            try:
                for attempt in range(2):
                    try:
                        response = await self.client.post(
                            "record_application_error", json={"p_event": event}
                        )
                        if response.is_success:
                            break
                        status = database_status(response)
                        if response.status_code < 500 and response.status_code != 429:
                            raise ValueError
                    except httpx.HTTPError:
                        status = {"database_code": "transport"}
                    if attempt == 0:
                        await asyncio.sleep(0.25)
                else:
                    raise ValueError
            except ValueError:
                self.dropped += 1
                logger.error(
                    json.dumps(
                        {
                            "event": "diagnostic_write_failed",
                            "reference_id": event["reference_id"],
                            **status,
                        }
                    )
                )
            finally:
                self.queue.task_done()

    async def start(self) -> asyncio.Task[None] | None:
        if not self.key or not self.base:
            return None
        self.client = httpx.AsyncClient(
            base_url=self.base,
            headers={"apikey": self.key.get_secret_value()},
            timeout=2,
            trust_env=False,
        )
        return asyncio.create_task(self.deliver())

    async def stop(self, task: asyncio.Task[None] | None) -> None:
        if task and self.client:
            try:
                await asyncio.wait_for(self.queue.join(), timeout=4)
            except TimeoutError:
                logger.error('{"event":"diagnostic_shutdown_timeout"}')
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            await self.client.aclose()
            self.client = None

    def provider_failure(self) -> None:
        self.submit(
            {
                "reference_id": str(uuid4()),
                "occurred_at": datetime.now(UTC).isoformat(),
                "source": "provider",
                "operation": "startup_guidance",
                "function_name": "evaluate_example",
                "module_name": "app.services.investigations.provider",
                "error_type": "ProviderFailure",
                "error_code": "provider",
                "error_statement": STATEMENTS["provider"],
                "http_status": 503,
            }
        )
