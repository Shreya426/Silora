from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Label = Annotated[str, Field(min_length=1, max_length=256, pattern=r"\S")]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Confidence(Contract):
    confidence: Decimal | None = Field(default=None, ge=0, le=1, decimal_places=4)
    confidence_reason: Label | None = None

    @model_validator(mode="after")
    def require_score_or_reason(self) -> Self:
        if (self.confidence is None) == (self.confidence_reason is None):
            raise ValueError("Provide either a confidence score or an unavailable reason")
        return self


class SourceDetails(Contract):
    engine_version: Label | None = None
    normalization: Label | None = None


class PageLocation(SourceDetails):
    kind: Literal["page"]
    page: int = Field(gt=0)
    span: tuple[int, int] | None = None
    box: tuple[float, float, float, float] | None = None

    @model_validator(mode="after")
    def validate_coordinates(self) -> Self:
        if self.span and not 0 <= self.span[0] < self.span[1]:
            raise ValueError("Invalid text span")
        if self.box:
            left, top, right, bottom = self.box
            if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
                raise ValueError("Expected normalized page coordinates")
        return self


class CellLocation(SourceDetails):
    kind: Literal["cell"]
    sheet: Label | None = None
    row: int = Field(gt=0)
    column: int = Field(gt=0)
    table: int | None = Field(default=None, ge=0)
    page: int | None = Field(default=None, gt=0)


class ParagraphLocation(Contract):
    kind: Literal["paragraph"]
    paragraph: int = Field(gt=0)


SourceLocation = Annotated[
    PageLocation | CellLocation | ParagraphLocation, Field(discriminator="kind")
]
