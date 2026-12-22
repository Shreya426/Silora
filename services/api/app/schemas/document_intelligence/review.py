from datetime import datetime
from decimal import Decimal
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from .provenance import Contract


class ReviewRequest(Contract):
    extraction_id: UUID
    expected_revision: int = Field(ge=0)
    note: str | None = Field(default=None, max_length=1000)


class FieldReview(ReviewRequest):
    fact_id: UUID
    action: Literal["accepted", "corrected", "rejected"]
    new_value: str | int | bool | None = None

    @model_validator(mode="after")
    def validate_correction(self) -> Self:
        if (self.action == "corrected") != (self.new_value is not None) or (
            isinstance(self.new_value, str) and not self.new_value.strip()
        ):
            raise ValueError("Only a correction may supply a nonempty replacement")
        return self


class VersionReview(ReviewRequest):
    action: Literal["confirmed", "rejected"]


class ReviewRecord(BaseModel):
    id: UUID
    workspace_id: UUID
    extraction_id: UUID
    reviewer_id: UUID
    revision: int = Field(gt=0)
    created_at: datetime
    note: str | None


class FieldReviewRecord(ReviewRecord):
    fact_id: UUID
    action: Literal["accepted", "corrected", "rejected"]
    prior_value: str | int | bool | Decimal | None
    new_value: str | int | bool | Decimal | None


class VersionReviewRecord(ReviewRecord):
    document_id: UUID
    case_id: UUID
    action: Literal["confirmed", "rejected"]
