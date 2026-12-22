from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from app.schemas.reconciliation import Contract

Intent = Literal["transaction", "anomaly", "relationship", "trail", "discrepancy", "unknown"]


class Question(Contract):
    session: UUID
    expected: int = Field(ge=0, le=99)
    objective: str = Field(min_length=1, max_length=300)
    question: str = Field(min_length=1, max_length=600)
    run: UUID | None = None
    focus: str = Field(default="", max_length=128)
    target: str = Field(default="", max_length=128)
    note: str = Field(default="", max_length=800)
    action: Literal["ask", "record", "close"] = "ask"

    @model_validator(mode="after")
    def valid_text(self) -> Self:
        if (
            not self.question.strip()
            or not self.objective.strip()
            or self.action == "record"
            and not self.note.strip()
        ):
            raise ValueError("Missing investigation text")
        return self


class Citation(Contract):
    record: str
    document: UUID
    extraction: UUID
    version: int
    revision: int
    facts: list[UUID]
    category: str
    day: str | None
    currency: str | None
    amount: str | None
    excerpt: str


class Claim(Contract):
    kind: Literal["fact", "finding", "candidate", "contradiction", "decision", "interpretation"]
    source: str
    text: str
    references: list[str] = Field(min_length=1)


class Answer(Contract):
    intent: Intent
    claims: list[Claim]
    citations: list[Citation]
    gaps: list[str]
    period: str
    trace: list[str]
    workflow: str = "investigate-1"
    prompt: str = "review-2"
    provider: str = "local"
    tokens: int = 0
    subject: str = ""
    destination: str = ""
    synthetic_audit: list[tuple[str, str, int]] = Field(default_factory=list)
    status: Literal["answered", "insufficient", "failed", "recorded", "closed"]
    elapsed_ms: int = 0


class Turn(Contract):
    request: Question
    answer: Answer
    at: datetime
    stale: bool
    version: int
    digest: str
    review_count: int
