from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict


class Sensitivity(StrEnum):
    PERSONAL = "personal"
    BUSINESS = "business_sensitive"
    UNCERTAIN = "potentially_personal"


class GovernancePolicy(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    version: Literal["local-1"] = "local-1"
    mode: Literal["mask", "label"] = "label"
    outbound: Literal[False] = False


def classify(entity: str, context: str) -> Sensitivity:
    if entity in {"PERSON", "RESIDENTIAL_ADDRESS", "AADHAAR", "PERSONAL_FINANCE"}:
        return Sensitivity.PERSONAL
    if entity == "IFSC":
        return Sensitivity.BUSINESS
    if any(
        word in context.casefold()
        for word in ("individual", "personal", "proprietor", "residential", "employee")
    ):
        return Sensitivity.PERSONAL
    if any(
        word in context.casefold()
        for word in ("corporate", "company", "business", "pvt ltd", "llp")
    ):
        return Sensitivity.BUSINESS
    return Sensitivity.UNCERTAIN
