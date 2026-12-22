"""Raw strings remain untouched. Typed values are optional, never inferred."""

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BeforeValidator, Field

from .provenance import Confidence, Contract, Label, SourceLocation


class EvidenceValue[T](Confidence):
    raw_value: str = Field(min_length=1, max_length=16384)
    normalized_value: T | None = None
    source_locator: SourceLocation
    extraction_method: Label


def exact_decimal(value: object) -> object:
    if isinstance(value, (float, bool)):
        raise ValueError("Use an exact numeric string or decimal")  # noqa: TRY004 - Pydantic converts ValueError to a field error.
    return value


def calendar_date(value: object) -> object:
    if (
        type(value) is date
        or isinstance(value, str)
        and len(value) == 10
        and value[4] == "-"
        and value[7] == "-"
    ):
        return value
    raise ValueError("Expected an ISO calendar date")


Money = EvidenceValue[
    Annotated[Decimal, Field(max_digits=20, decimal_places=2), BeforeValidator(exact_decimal)]
]
Quantity = EvidenceValue[
    Annotated[Decimal, Field(max_digits=20, decimal_places=6), BeforeValidator(exact_decimal)]
]
Currency = EvidenceValue[Annotated[str, Field(pattern="^[A-Z]{3}$")]]
Text = EvidenceValue[Label]
DateValue = EvidenceValue[Annotated[date, BeforeValidator(calendar_date)]]


class Item(Contract):
    unit: Text | None = None
    product: Text | None = None
    quantity: Quantity | None = None
    rate: Money | None = None
    amount: Money | None = None


class CommercialDocument(Contract):
    vendor: Text | None = None
    seller: Text | None = None
    buyer: Text | None = None
    currency: Currency | None = None
    total: Money | None = None
    items: list[Item] = Field(default_factory=list, max_length=5000)


class Invoice(CommercialDocument):
    seller_account: Text | None = None
    seller_ifsc: Text | None = None
    reference: Text | None = None
    order_reference: Text | None = None
    category: Literal["invoice"]
    invoice_number: Text | None = None
    invoice_date: DateValue | None = None
    due_date: DateValue | None = None
    gstin: (
        EvidenceValue[
            Annotated[str, Field(pattern="^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][A-Z0-9]Z[A-Z0-9]$")]
        ]
        | None
    ) = None
    subtotal: Money | None = None
    cgst: Money | None = None
    sgst: Money | None = None
    igst: Money | None = None


class PurchaseOrder(CommercialDocument):
    category: Literal["purchase_order"]
    order_number: Text | None = None
    order_date: DateValue | None = None


class DeliveryChallan(Contract):
    category: Literal["delivery_challan"]
    challan_number: Text | None = None
    dispatch_date: DateValue | None = None
    recipient: Text | None = None
    order_reference: Text | None = None
    items: list[Item] = Field(default_factory=list, max_length=5000)


class Payment(Contract):
    direction: Text | None = None
    invoice_reference: Text | None = None
    original_reference: Text | None = None
    event_type: Text | None = None
    fee: Money | None = None
    payer: Text | None = None
    recipient: Text | None = None
    payment_date: DateValue | None = None
    amount: Money | None = None
    currency: Currency | None = None


class Receipt(Payment):
    category: Literal["receipt"]
    receipt_number: Text | None = None
    payment_method: Text | None = None
    reference: Text | None = None


class PaymentProof(Payment):
    category: Literal["payment_proof"]
    reference: Text | None = None
    channel: Text | None = None


class Adjustment(CommercialDocument):
    note_number: Text | None = None
    issue_date: DateValue | None = None
    invoice_reference: Text | None = None
    reason: Text | None = None
    tax: Money | None = None


class CreditNote(Adjustment):
    category: Literal["credit_note"]


class DebitNote(Adjustment):
    category: Literal["debit_note"]


class StatementRow(Contract):
    invoice_reference: Text | None = None
    original_reference: Text | None = None
    event_type: Text | None = None
    fee: Money | None = None
    transaction_date: DateValue | None = None
    description: Text | None = None
    reference: Text | None = None
    debit: Money | None = None
    credit: Money | None = None
    balance: Money | None = None


class BankStatement(Contract):
    account: Text | None = None
    ifsc: Text | None = None
    category: Literal["bank_statement"]
    account_holder: Text | None = None
    bank_name: Text | None = None
    period: Text | None = None
    currency: Currency | None = None
    transactions: list[StatementRow] = Field(default_factory=list, max_length=5000)


class Agreement(Contract):
    organization: Text | None = None
    individual: Text | None = None
    category: Literal["contract"]
    parties: list[Text] = Field(default_factory=list, max_length=100)
    effective_date: DateValue | None = None
    terms: list[Text] = Field(default_factory=list, max_length=500)


class OtherDocument(Contract):
    category: Literal["other"]
    title: Text | None = None


DocumentPayload = Annotated[
    Invoice
    | PurchaseOrder
    | DeliveryChallan
    | Receipt
    | PaymentProof
    | CreditNote
    | DebitNote
    | BankStatement
    | Agreement
    | OtherDocument,
    Field(discriminator="category"),
]
