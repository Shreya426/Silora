from typing import Any
from uuid import UUID

import httpx
from fastapi import HTTPException

from app.config import Settings
from app.repositories.postgrest import Postgrest
from app.repositories.transport import publish
from app.schemas.reconciliation import Command, Snapshot


class VersionWriter:
    def __init__(self, settings: Settings):
        self.pool: httpx.BaseTransport | None = None
        self.key = settings.supabase_secret_key
        self.url = str(settings.supabase_url).rstrip("/") + "/rest/v1/rpc/append_reconciliation"

    def append(self, scope: dict[str, str], actor: UUID, command: Command, result: Snapshot) -> int:
        if not self.key:
            raise HTTPException(503, "Reconciliation storage unavailable.")
        if len(result.model_dump_json().encode()) > 6000000:
            raise HTTPException(422, "Case exceeds the interactive storage limit.")
        try:
            response = publish(
                self.pool,
                self.url,
                headers={"apikey": self.key.get_secret_value()},
                timeout=15,
                json={
                    **scope,
                    "p_actor": str(actor),
                    "p_command": command.model_dump(mode="json"),
                    "p_result": result.model_dump(mode="json"),
                },
            )
            if response.status_code == 409:
                raise HTTPException(409, "Evidence or review changed. Reload before deciding.")
            if response.status_code == 403:
                raise HTTPException(403, "Access denied or case locked.")
            response.raise_for_status()
            return int(response.json())
        except (httpx.HTTPError, ValueError, TypeError):
            raise HTTPException(503, "Save outcome unavailable. Reload before retrying.") from None


class ReconciliationRepository:
    def __init__(self, db: Postgrest, writer: VersionWriter, workspace: UUID, case: UUID):
        self.db = db
        self.writer = writer
        self.scope = {"p_workspace": str(workspace), "p_case": str(case)}

    def state(self) -> dict[str, Any]:
        data, _ = self.db.send("POST", "rpc/reconciliation_state", {}, self.scope)
        return dict(data)

    def append(self, command: Command, result: Snapshot) -> int:
        return self.writer.append(self.scope, self.db.user_id, command, result)
