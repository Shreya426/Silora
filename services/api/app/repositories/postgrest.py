import json
import logging
import time
from collections.abc import Iterator
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

import httpx
from fastapi import Depends, HTTPException, Request

from app.auth import Identity, SupabaseAuthorization, current_user
from app.repositories.database_status import database_status

Row = dict[str, Any]
Actor = Annotated[Identity, Depends(current_user)]


class MissingDatabaseFunction(HTTPException):
    def __init__(self) -> None:
        super().__init__(503, "Database function unavailable.")


class Postgrest:
    def __init__(self, client: httpx.Client, user_id: UUID):
        self.client = client
        self.user_id = user_id

    def send(
        self,
        method: str,
        path: str,
        params: dict[str, str] | None = None,
        values: Row | None = None,
    ) -> tuple[Any, int]:
        started = time.monotonic()
        status: dict[str, str | int] = {"database_code": "transport"}
        try:
            response = self.client.request(
                method,
                path,
                params=params,
                json=values,
                headers={"Prefer": "count=exact" if method == "GET" else "return=representation"},
            )
            status = database_status(response)
        except httpx.HTTPError:
            raise HTTPException(503, "Database unavailable. Refresh before retrying.") from None
        finally:
            logging.getLogger("silora.database").info(
                json.dumps(
                    {
                        "event": "postgrest",
                        **status,
                        "operation": path
                        if path.isidentifier() or path.removeprefix("rpc/").isidentifier()
                        else "query",
                        "duration_ms": round((time.monotonic() - started) * 1000, 2),
                    }
                )
            )
        if not response.is_success:
            errors = {
                401: "Your session expired. Log in again.",
                403: "Your role does not allow this operation.",
                409: "That reference or file already exists in this workspace or case.",
                400: "Check your inputs and the current case status.",
                416: "Page outside the available range.",
            }
            code = response.status_code
            if (
                code == 404
                and path.startswith("rpc/")
                and status.get("database_code") == "PGRST202"
            ):
                raise MissingDatabaseFunction()
            if code == 409 and path == "rpc/resolve_entity_pair":
                raise HTTPException(409, "Candidate or source changed. Reload before deciding.")
            if code == 409 and path in {"rpc/enqueue_document", "rpc/review_document_extraction"}:
                raise HTTPException(409, "Processing or review state changed. Refresh and retry.")
            if code in errors:
                raise HTTPException(code, errors[code])
            raise HTTPException(503, "Could not complete the database request.")
        result = json.loads(response.content, parse_float=Decimal) if response.content else []
        count = response.headers.get("content-range", "").split("/")[-1]
        return result, int(count) if count.isdigit() else 0

    def rows(self, path: str, params: dict[str, str]) -> list[Row]:
        records: list[Row] = self.send("GET", path, params)[0]
        return records

    def one(self, method: str, path: str, params: dict[str, str], values: Row | None = None) -> Row:
        records: list[Row] = self.send(method, path, params, values)[0]
        if len(records) != 1:
            raise HTTPException(404, "Record unavailable or changed. Refresh and try again.")
        return records[0]


def user_database(request: Request, user: Actor) -> Iterator[Postgrest]:
    auth: SupabaseAuthorization = request.app.state.auth
    if not auth.publishable_key:
        raise HTTPException(503, "Database configuration unavailable")
    with httpx.Client(
        transport=auth.pool,
        trust_env=False,
        base_url=auth.supabase_origin + "/rest/v1/",
        headers={
            "apikey": auth.publishable_key.get_secret_value(),
            "Authorization": "Bearer " + user.token.get_secret_value(),
        },
        timeout=10,
    ) as client:
        yield Postgrest(client, user.user_id)


Database = Annotated[Postgrest, Depends(user_database)]
