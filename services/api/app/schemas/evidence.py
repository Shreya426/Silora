from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class Document(BaseModel):
    id: UUID
    workspace_id: UUID
    case_id: UUID
    original_name: str
    media_type: str
    size_bytes: int
    sha256: str
    uploaded_by: UUID
    created_at: datetime
    document_type: str | None
    status: str


class DocumentPage(BaseModel):
    items: list[Document]
    total: int
    page: int
    page_size: int


class Activity(BaseModel):
    id: UUID
    case_id: UUID | None
    actor_id: UUID | None
    event_type: str
    occurred_at: datetime
    payload: dict[str, str | bool]


class ActivityPage(BaseModel):
    items: list[Activity]
    total: int
    page: int
    page_size: int


class Metrics(BaseModel):
    active: int
    statuses: dict[str, int]
    priorities: dict[str, int]
    amounts: dict[str, str]
