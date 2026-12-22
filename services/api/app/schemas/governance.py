from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.services.governance.policy import Sensitivity


class Span(BaseModel):
    entity: Literal[
        "PERSON",
        "PAN",
        "GSTIN",
        "EMAIL",
        "PHONE",
        "ACCOUNT",
        "AADHAAR",
        "IFSC",
        "PERSONAL_FINANCE",
        "RESIDENTIAL_ADDRESS",
        "UPI",
        "ID_FRAGMENT",
    ]
    start: int
    end: int
    recognizer: Literal["IndianEvidenceRecognizer", "en_core_web_sm"]
    sensitivity: Sensitivity
    confidence: None = None
    status: Literal["overlap", "detected", "ambiguous"]
    finding: Literal[
        "context_required",
        "overlapping_span",
        "format_only",
        "model_prediction",
        "partial_identifier",
    ]


class OffsetMap(BaseModel):
    source_start: int
    source_end: int
    output_start: int
    output_end: int


class PagePreview(BaseModel):
    page: int
    preview: str = Field(
        pattern=r"^(?:[ :|\n*]|\[(?:PERSON|PAN|GSTIN|EMAIL|PHONE|ACCOUNT|AADHAAR|IFSC|PERSONAL_FINANCE|RESIDENTIAL_ADDRESS|UPI|ID_FRAGMENT|HIDDEN|SENSITIVE)\]|INVOICE|NUMBER|DATE|SELLER|BUYER|ACCOUNT|NAME|EMAIL|PHONE|ADDRESS|TOTAL|BANK|GSTIN|PAN|AADHAAR|TAX|PAYMENT|RECEIPT|STATEMENT|AMOUNT|REFERENCE)*$"
    )
    detections: list[Span]
    mapping: list[OffsetMap]


class PrivacyPreview(BaseModel):
    status: Literal["ready", "failed", "legacy"]
    policy: Literal["local-1"] | None = None
    mode: Literal["mask", "label"] | None = None
    pages: list[PagePreview] = Field(default_factory=list)


class CanonicalValue(BaseModel):
    path: str
    row: int | None
    version: Literal["canonical-1"] = "canonical-1"
    transformation: str
    value: str | None
    status: Literal["valid", "ambiguous", "invalid", "missing", "conflicting"]
    reason: str | None


class Entity(BaseModel):
    path: str
    row: int | None
    kind: Literal[
        "customer", "supplier", "vendor", "organization", "individual", "bank", "account", "party"
    ]
    display: str
    alias: str
    identifier: str | None
    identifier_path: str | None


Decision = Literal["same", "distinct", "defer"]


class Resolution(BaseModel):
    model_config = ConfigDict(extra="forbid")
    left_id: UUID
    right_id: UUID
    expected_revision: int = Field(ge=0)
    decision: Decision


class Pair(BaseModel):
    left_id: UUID
    right_id: UUID
    source: str
    candidate: str
    source_fact: UUID
    candidate_fact: UUID
    document_id: UUID
    extraction_id: UUID
    reason: Literal["alias", "identifier", "conflict"]
    revision: int
    decision: Decision | None
    reviewer_id: UUID | None
    created_at: datetime | None


class ProtectedField(BaseModel):
    fact: UUID
    revision: int | None
    field: PagePreview


class Standardization(BaseModel):
    revision: int | None = None
    projection: Literal["pending", "failed", "ready"] | None = None
    protected_fields: list[ProtectedField] = Field(default_factory=list)
    status: Literal["ready", "failed", "legacy"]
    canonical: list[CanonicalValue] = Field(default_factory=list)
    entities: list[Entity] = Field(default_factory=list)
    duplicates: list[str] = Field(default_factory=list)
    pairs: list[Pair] = Field(default_factory=list)
    corrected: bool = False
