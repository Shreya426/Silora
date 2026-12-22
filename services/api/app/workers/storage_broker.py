"""Internal ASGI factory. Serve only over a permission-restricted Unix socket."""

import hashlib
from pathlib import Path
from uuid import UUID

import httpx
from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

from app.config import Settings
from app.repositories.document_intelligence.worker_repository import BrokerRepository
from app.schemas.document_intelligence.processing import Claim
from app.services.storage import DocumentStorageService, object_path


class Ticket(BaseModel, extra="forbid"):
    job_id: UUID
    owner: UUID
    attempt: int = Field(ge=1, le=10)


def create_broker() -> FastAPI:
    settings = Settings()
    repository = BrokerRepository(settings)
    storage = DocumentStorageService(settings)
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)

    @app.post("/original")
    def original(ticket: Ticket) -> Response:
        item = repository.bound_input(ticket.job_id, ticket.owner, ticket.attempt)
        if not item or item.size_bytes > settings.processing_max_bytes:
            raise HTTPException(403, "Invalid lease")
        path = object_path(
            item.workspace_id,
            item.case_id,
            item.id,
            item.uploaded_by,
            item.sha256,
            item.size_bytes,
            item.media_type,
            item.original_name,
        )
        if path != item.object_key:
            raise HTTPException(403, "Invalid binding")
        return Response(
            storage.download(path, item.sha256),
            headers={"Cache-Control": "no-store"},
            media_type="application/octet-stream",
        )

    return app


class LeaseStorage:
    def __init__(self, socket: Path):
        self.socket = socket

    def retrieve(self, job: Claim) -> bytes:
        ticket = Ticket(job_id=job.id, owner=job.lease_owner, attempt=job.attempt_count)
        try:
            with httpx.Client(
                transport=httpx.HTTPTransport(uds=str(self.socket)), timeout=40
            ) as client:
                result = client.post("http://broker/original", json=ticket.model_dump(mode="json"))
                if result.status_code in (403, 502):
                    raise HTTPException(502, "Original unavailable")
                result.raise_for_status()
        except httpx.HTTPError:
            raise HTTPException(503, "Broker unavailable") from None
        if hashlib.sha256(result.content).hexdigest() != job.source_sha256:
            raise HTTPException(502, "Integrity check failed")
        return result.content
