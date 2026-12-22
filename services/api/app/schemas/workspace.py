from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.auth import Role


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class WorkspaceInput(InputModel):
    name: str = Field(min_length=1, max_length=160)
    business_type: str | None = Field(default=None, max_length=100)
    industry: str | None = Field(default=None, max_length=100)
    country: str = Field(default="India", min_length=1, max_length=80)
    state: str | None = Field(default=None, max_length=80)
    city: str | None = Field(default=None, max_length=80)
    gstin: str | None = Field(
        default=None, pattern=r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z]Z[0-9A-Z]$"
    )
    contact_email: str | None = Field(
        default=None, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    )
    contact_phone: str | None = Field(default=None, pattern=r"^[+0-9() -]{7,24}$")


class Workspace(WorkspaceInput):
    model_config = ConfigDict(extra="ignore")
    id: UUID
    role: Role
    has_cases: bool = False


class Member(BaseModel):
    user_id: UUID
    display_name: str | None = None
    role: Role
    active: bool


class MembershipChange(InputModel):
    role: Literal["admin", "reviewer", "member"] | None = None
    active: bool | None = None

    @model_validator(mode="after")
    def require_change(self) -> "MembershipChange":
        if self.role is None and self.active is None:
            raise ValueError("No change specified")
        return self
