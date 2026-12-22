from typing import Any
from uuid import UUID

import httpx
from fastapi import HTTPException

from app.config import Settings
from app.repositories.postgrest import Postgrest
from app.repositories.transport import publish
from app.schemas.intelligence import Analysis, Verdict


class AnalysisPublisher:
    def __init__(self, settings: Settings):
        self.pool: httpx.BaseTransport | None = None
        self.url = str(settings.supabase_url).rstrip("/") + "/rest/v1/rpc/save_intelligence"
        self.key = settings.supabase_secret_key

    def save(self, payload: dict[str, Any]) -> UUID:
        if not self.key:
            raise HTTPException(503, "Analysis storage unavailable.")
        try:
            response = publish(
                self.pool,
                self.url,
                json=payload,
                headers={"apikey": self.key.get_secret_value()},
                timeout=15,
            )
            if response.status_code in (403, 409):
                raise HTTPException(
                    response.status_code, "Access or evidence changed. Refresh the case."
                )
            response.raise_for_status()
            return UUID(response.json())
        except (httpx.HTTPError, ValueError, TypeError):
            raise HTTPException(
                503, "Analysis could not be verified. Reload runs before retrying."
            ) from None


class IntelligenceRepository:
    def __init__(self, db: Postgrest, publisher: AnalysisPublisher, workspace: UUID, case: UUID):
        self.db = db
        self.publisher = publisher
        self.scope = {"p_workspace": str(workspace), "p_case": str(case)}

    def state(self, run: UUID | None = None, review: Verdict | None = None) -> dict[str, Any]:
        try:
            data, _ = self.db.send(
                "POST",
                "rpc/intelligence_state",
                {},
                {
                    **self.scope,
                    "p_run": str(run) if run else None,
                    "p_review": review.model_dump() if review else None,
                },
            )
            return dict(data)
        except HTTPException as error:
            if error.status_code == 409:
                raise HTTPException(
                    409, "Analysis or decision changed. Reload current evidence."
                ) from None
            raise

    def save(self, analysis: Analysis, version: int, digest: str) -> UUID:
        if len(analysis.model_dump_json().encode()) > 5000000:
            raise HTTPException(422, "Narrow the observation period.")
        return self.publisher.save(
            {
                **self.scope,
                "p_actor": str(self.db.user_id),
                "p_version": version,
                "p_digest": digest,
                "p_analysis": analysis.model_dump(mode="json"),
            }
        )
