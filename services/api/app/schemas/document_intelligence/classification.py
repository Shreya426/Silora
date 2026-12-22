from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from .provenance import Confidence, Label

Category = Literal[
    "invoice",
    "receipt",
    "bank_statement",
    "purchase_order",
    "delivery_challan",
    "credit_note",
    "debit_note",
    "payment_proof",
    "contract",
    "other",
]


class DocumentClassification(Confidence):
    category: Category | None = None
    decision: Literal["known", "unknown", "ambiguous"]
    indicators: list[Label] = Field(default_factory=list, max_length=64)

    @model_validator(mode="after")
    def validate_decision(self) -> Self:
        if (self.decision == "known") != (self.category is not None):
            raise ValueError("Only known classifications have a category")
        return self


class StoredClassification(DocumentClassification):
    workspace_id: UUID
    case_id: UUID
    document_id: UUID
    extraction_id: UUID
    created_at: datetime
    updated_at: datetime
