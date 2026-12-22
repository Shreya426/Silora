from typing import Any
from uuid import UUID

import httpx
from fastapi import HTTPException

from app.config import Settings
from app.repositories.transport import publish


class InvestigationWriter:
    def __init__(self, settings: Settings):
        self.pool: httpx.BaseTransport | None = None
        self.url = str(settings.supabase_url).rstrip("/") + "/rest/v1/rpc/append_investigation"
        self.key = settings.supabase_secret_key

    def append(self, scope: dict[str, str], actor: UUID, payload: dict[str, Any]) -> None:
        if not self.key:
            raise HTTPException(503, "Investigation storage unavailable.")
        try:
            response = publish(
                self.pool,
                self.url,
                json={**scope, "p_actor": str(actor), **payload},
                headers={"apikey": self.key.get_secret_value()},
                timeout=10,
            )
            if response.status_code in (403, 409):
                raise HTTPException(
                    response.status_code, "Access, session or evidence changed. Reload."
                )
            response.raise_for_status()
            if response.json() != payload["p_request"]["expected"] + 1:
                raise ValueError
        except (httpx.HTTPError, ValueError):
            raise HTTPException(
                503, "Save outcome unknown. Reload the investigation before retrying."
            ) from None
