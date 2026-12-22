from datetime import datetime
from typing import Any, Literal, Self
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from .extraction import ExtractionResult
from .provenance import Confidence, Contract, Label, SourceLocation

PIPELINE_VERSION = "local-v1"


class StartProcessing(Contract):
    request_key: UUID


class JobReference(Contract):
    job_id: UUID


class Claim(BaseModel):
    id: UUID
    workspace_id: UUID
    case_id: UUID
    document_id: UUID
    source_sha256: str
    pipeline_version: str
    lease_owner: UUID
    lease_until: datetime
    attempt_count: int
    max_attempts: int


class BoundOriginal(Contract):
    id: UUID
    workspace_id: UUID
    case_id: UUID
    original_name: str
    media_type: str
    size_bytes: int
    sha256: str
    uploaded_by: UUID
    object_key: str


class MachineField(Confidence):
    fact_type: Label
    raw_value: str = Field(min_length=1, max_length=16384)
    normalized_value: str | None
    row_index: int | None = Field(default=None, ge=0)
    extraction_method: Label
    source_locator: SourceLocation


class Publication(Contract):
    governance: dict[str, Any] = Field(default_factory=dict, exclude=True, repr=False)
    status: Literal["completed", "partially_completed"]
    result: ExtractionResult
    fields: list[MachineField] = Field(max_length=10000)
    page_methods: list[Literal["docling_parse", "tesseract", "csv"]] = Field(
        min_length=1, max_length=500
    )
    classification_method: Label

    @model_validator(mode="after")
    def verify_sources(self) -> Self:
        seen = set()
        for field in self.fields:
            source = field.source_locator
            page = getattr(source, "page", None)
            identity = (field.fact_type, field.row_index)
            if identity in seen or not field.fact_type.startswith(
                str(self.result.classification.category) + "."
            ):
                raise ValueError("Duplicate or unrelated fact")
            seen.add(identity)
            if page is None:
                if (
                    source.kind != "cell"
                    or self.page_methods != ["csv"]
                    or field.extraction_method != "csv"
                ):
                    raise ValueError("Missing source page")
            elif (
                page > len(self.page_methods)
                or self.page_methods[page - 1] != field.extraction_method
            ):
                raise ValueError("Invalid source page or method")
        return self
