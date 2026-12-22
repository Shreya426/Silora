from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from app.schemas.reconciliation import Contract, Money


class Window(Contract):
    start: date
    end: date
    periods: int = Field(default=4, ge=3, le=12)
    multiple: int = Field(default=3, ge=2, le=20)
    threshold: Money | None = None
    currency: str | None = Field(default=None, pattern="^[A-Z]{3}$")

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1

    @property
    def since(self) -> date:
        return self.start - timedelta(days=self.days * self.periods)

    @model_validator(mode="after")
    def validate_window(self) -> Self:
        if (
            not 1 <= self.days <= 366
            or self.start.year < 1900
            or bool(self.threshold) != bool(self.currency)
        ):
            raise ValueError("Check observation dates and threshold currency")
        return self


class Binding(Contract):
    extraction: UUID
    account: UUID | None = None
    identifier: UUID | None = None
    facts: list[UUID]


class Evidence(Contract):
    record: str
    document: UUID
    extraction: UUID
    version: int
    revision: int
    facts: list[UUID]
    day: date | None
    category: str
    amount: Decimal | None
    currency: str | None


class Node(Contract):
    id: str
    label: str
    kind: Literal[
        "organization",
        "payer",
        "recipient",
        "account_holder",
        "customer",
        "supplier",
        "vendor",
        "individual",
        "account",
        "transaction",
        "invoice",
        "payment",
        "support",
        "adjustment",
        "identifier",
    ]
    records: list[str]
    degree: int = 0
    component: int = 0
    centrality: float = 0
    bridge: float | None = None


class Edge(Contract):
    source: str
    target: str
    relation: str
    records: list[str]
    confirmed: bool = True


class Finding(Contract):
    id: str
    category: Literal[
        "relationship",
        "amount",
        "frequency",
        "temporal",
        "sequence",
        "counterparty",
        "network",
        "coverage",
        "indicator",
    ]
    rule: str
    subject: str
    observed: str
    baseline: str
    explanation: str
    records: list[str]
    currency: str | None = None
    constituents: list[str] = Field(default_factory=list)
    version: str = "1"


class Analysis(Contract):
    engine: Literal["financial-1"] = "financial-1"
    window: Window
    evidence: list[Evidence]
    nodes: list[Node]
    edges: list[Edge]
    findings: list[Finding]
    exclusions: dict[str, int]
    metrics: dict[str, str]


class Verdict(Contract):
    finding: str = Field(max_length=128, min_length=1)
    expected: int = Field(ge=0)
    action: Literal["observed", "dismissed", "deferred"]
    note: str = Field(max_length=800)


class Decision(Verdict):
    actor: UUID
    at: datetime


class Summary(Contract):
    id: UUID
    workspace: UUID
    case_id: UUID
    created: datetime
    actor: UUID
    reconciliation: int
    digest: str
    window: Window
    stale: bool


class Run(Summary):
    analysis: Analysis
    decisions: list[Decision]


class Movement(Contract):
    record: str
    sender: str | None
    receiver: str | None
    day: date
    currency: str
    amount: Money
    sources: list[str]
