from datetime import datetime
from typing import Self
from uuid import UUID

from pydantic import Field, model_validator

from .classification import DocumentClassification
from .payloads import DocumentPayload
from .provenance import Confidence, Contract, Label, SourceLocation


class ValidationIssue(Contract):
    field_path: Label
    code: Label
    row_index: int | None = Field(default=None, ge=0)
    explanation: Label | None = None


class ExtractionMetadata(Contract):
    schema_version: int = Field(gt=0)
    missing_fields: list[Label] = Field(default_factory=list, max_length=1000)
    validation_errors: list[ValidationIssue] = Field(default_factory=list, max_length=1000)


class ExtractionResult(ExtractionMetadata):
    classification: DocumentClassification
    payload: DocumentPayload | None = None

    @model_validator(mode="after")
    def match_category(self) -> Self:
        if self.classification.category != (self.payload.category if self.payload else None):
            raise ValueError("Classification and payload disagree")
        return self


class ExtractionVersion(ExtractionMetadata):
    id: UUID
    workspace_id: UUID
    case_id: UUID
    document_id: UUID
    job_id: UUID
    version: int = Field(gt=0)
    review_revision: int = Field(ge=0)
    created_at: datetime
    updated_at: datetime


class ExtractedField(Confidence):
    id: UUID
    workspace_id: UUID
    case_id: UUID
    document_id: UUID
    extraction_id: UUID
    fact_type: Label
    row_index: int | None = Field(ge=0)
    raw_value: str
    normalized_value: str | int | bool | None
    source_locator: SourceLocation
    extraction_method: Label
    extractor_version: Label
