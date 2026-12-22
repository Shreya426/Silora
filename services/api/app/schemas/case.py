from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.workspace import InputModel

Status = Literal[
    "draft", "open", "processing", "awaiting_evidence", "review", "resolved", "archived"
]
Priority = Literal["low", "medium", "high", "urgent"]
Sort = Literal["recent", "oldest", "amount", "title"]


class CaseChanges(InputModel):
    title: str | None = Field(default=None, min_length=1, max_length=180)
    reference: str | None = Field(default=None, min_length=1, max_length=64)
    buyer_name: str | None = Field(default=None, max_length=180)
    buyer_details: str | None = Field(default=None, max_length=1000)
    supplier_name: str | None = Field(default=None, max_length=180)
    description: str | None = Field(default=None, max_length=4000)
    transaction_type: str | None = Field(default=None, max_length=100)
    disputed_amount: Decimal | None = Field(
        default=None, ge=0, max_digits=18, decimal_places=2, allow_inf_nan=False
    )
    currency: str | None = Field(default=None, pattern="^[A-Z]{3}$")
    invoice_reference: str | None = Field(default=None, max_length=100)
    purchase_order_reference: str | None = Field(default=None, max_length=100)
    transaction_date: date | None = None
    priority: Priority | None = None
    status: Status | None = None

    @model_validator(mode="after")
    def validate_required_changes(self) -> "CaseChanges":
        if not self.model_fields_set or any(
            getattr(self, k) is None
            for k in self.model_fields_set
            & {"title", "priority", "currency", "status", "reference"}
        ):
            raise ValueError("Required values cannot be cleared")
        return self


class CreateCase(CaseChanges):
    title: str = Field(min_length=1, max_length=180)
    currency: str = Field(default="INR", pattern="^[A-Z]{3}$")
    priority: Priority = "medium"
    status: Status = "open"


class CaseRecord(CreateCase):
    model_config = ConfigDict(extra="ignore")
    id: UUID
    workspace_id: UUID
    created_by: UUID
    updated_at: datetime
    created_at: datetime
    reference: str


class CasePage(BaseModel):
    items: list[CaseRecord]
    total: int
    page: int
    page_size: int


class CaseQuery(BaseModel):
    search: str = Field(default="", max_length=100)
    status: Status | None = None
    priority: Priority | None = None
    sort: Sort = "recent"
    page: int = Field(default=1, ge=1, le=100000)
    page_size: int = Field(default=15, ge=1, le=100)
