import hashlib
from uuid import UUID

import httpx
from fastapi import HTTPException

from app.config import Settings


class DocumentStorageService:
    """Privileged object transport only. Never accepts a path from an HTTP caller."""

    def __init__(self, settings: Settings):
        self.pool: httpx.BaseTransport | None = None
        self.endpoint = str(settings.supabase_url).rstrip("/") + "/storage/v1/object/"
        self.secret = settings.supabase_secret_key

    def _request(self, method: str, path: str, **options: object) -> httpx.Response:
        if not self.secret:
            raise HTTPException(503, "Private storage is not configured on the API.")
        try:
            with httpx.Client(
                transport=self.pool,
                trust_env=False,
                headers={"apikey": self.secret.get_secret_value()},
                timeout=35,
            ) as client:
                response = client.request(method, self.endpoint + path, **options)  # type: ignore[arg-type]
                response.raise_for_status()
                return response
        except httpx.HTTPError:
            raise HTTPException(
                503, "Storage unavailable. Refresh the document list before retrying."
            ) from None

    def upload(self, key: str, content: bytes, mime: str) -> None:
        self._request(
            "POST",
            "silora-documents/" + key,
            content=content,
            headers={"Content-Type": mime, "x-upsert": "false"},
        )

    def discard_unattached(self, key: str) -> None:
        self._request("DELETE", "silora-documents", json={"prefixes": [key]})

    def download(self, key: str, digest: str) -> bytes:
        original = self._request("GET", "silora-documents/" + key).content
        if hashlib.sha256(original).hexdigest() != digest:
            raise HTTPException(502, "File integrity check failed.")
        return original


def object_path(
    workspace_id: UUID,
    case_id: UUID,
    document_id: UUID,
    actor_id: UUID,
    digest: str,
    size: int,
    mime: str,
    name: str,
) -> str:
    binding = f"{document_id}{actor_id}{digest}{size}{mime}{name}"
    return f"{workspace_id}/{case_id}/{hashlib.sha256(binding.encode()).hexdigest()[:32]}"
