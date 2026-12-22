from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from app.schemas.document_intelligence.payloads import exact_decimal

Money = Annotated[
    Decimal, BeforeValidator(exact_decimal), Field(max_digits=20, decimal_places=2, gt=0)
]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Fact(Contract):
    id: UUID
    path: str
    row: int | None
    raw: str
    correction: int | None
    value: str | None
    status: str
    transformation: str | None
    locator: dict[str, object]
    method: str
    extractor: str


class Source(Contract):
    document: UUID
    extraction: UUID
    version: int
    revision: int
    category: str
    confirmed: bool
    ready: bool
    fields: list[Fact]
    missing: list[str]


class IdentityLink(Contract):
    first: UUID
    second: UUID
    decision: Literal["same", "distinct", "defer"]
    revision: int


class Inputs(Contract):
    documents: list[Source]
    identities: list[IdentityLink]


class Record(Contract):
    id: str
    document: UUID
    extraction: UUID
    version: int
    revision: int
    category: str
    kind: Literal[
        "invoice",
        "payment",
        "credit_note",
        "debit_note",
        "refund",
        "reversal",
        "support",
        "invalid",
    ]
    row: int | None = None
    amount: Money | None = None
    fee: Money | None = None
    currency: str | None = None
    date_value: date | None = None
    direction: str | None = None
    reference: str | None = None
    invoice_refs: list[str] = Field(default_factory=list)
    original_reference: str | None = None
    fields: list[Fact] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    issues: list[str] = Field(default_factory=list)


class Candidate(Contract):
    id: str
    invoice: str
    event: str
    matched: list[str]
    missing: list[str]
    conflicts: list[str]
    differences: list[str]
    eligible: bool
    original: str | None = None


class Command(Contract):
    request_id: UUID
    version: int = Field(ge=0)
    digest: str = Field(pattern="^[a-f0-9]{64}$")
    action: Literal["start", "confirm", "reject", "defer", "resolve", "reopen"]
    target: str = Field(default="", max_length=300)
    amount: Money | None = None
    include_fee: bool = False
    note: str = Field(default="", max_length=1000)


class Finding(Contract):
    id: str
    code: str
    records: list[str]
    kind: Literal["arithmetic", "evidence", "conflict"]
    resolved: bool = False


class Balance(Contract):
    record: str
    status: str
    paid: Decimal = Decimal(0)
    returned: Decimal = Decimal(0)
    adjustments: Decimal = Decimal(0)
    fees: Decimal = Decimal(0)
    remaining: Decimal | None = None


class EvidenceLink(Contract):
    first: str
    second: str
    rule: Literal["same_payment_reference", "order_reference"]
    conflicts: list[str] = Field(default_factory=list)


class Snapshot(Contract):
    links: list[EvidenceLink]
    engine: Literal["allocation-1"] = "allocation-1"
    records: list[Record]
    candidates: list[Candidate]
    findings: list[Finding]
    balances: list[Balance]
    decisions: dict[str, Command]
    outstanding: dict[str, Decimal]
    counts: dict[str, int]


class History(Contract):
    version: int
    actor: UUID
    created_at: datetime
    command: Command


class Review(Contract):
    version: int
    digest: str
    stale: bool
    result: Snapshot
    history: list[History]
