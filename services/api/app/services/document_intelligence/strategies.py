"""Category-specific label maps refer to the 4.2 payload field names."""

from dataclasses import dataclass, field

from app.schemas.document_intelligence.classification import Category


@dataclass(frozen=True)
class Strategy:
    required: tuple[str, ...]
    labels: dict[str, str]
    table: str | None = None
    columns: dict[str, str] = field(default_factory=dict)


def aliases(**names: str) -> dict[str, str]:
    return {
        label: key
        for key, variants in names.items()
        for label in (key.replace("_", " ") + "|" + variants).split("|")
        if label
    }


COMMERCIAL = aliases(
    vendor="vendor name",
    seller="supplier|seller name|sold by",
    buyer="bill to|buyer name",
    currency="currency code",
    total="total amount|grand total|invoice total|net amount",
)
ITEMS = aliases(
    unit="uom|units",
    product="description|item|particulars",
    quantity="qty",
    rate="unit price|price",
    amount="line total|value",
)
EVENT = aliases(
    invoice_reference="invoice no|invoice number|invoices",
    original_reference="original utr|original payment reference",
    event_type="transaction type",
    fee="bank charges|transaction fee|deduction",
)
PAYMENT = EVENT | aliases(
    direction="debit or credit",
    payer="paid by|sender",
    recipient="merchant|payee|beneficiary",
    payment_date="date|transaction date",
    amount="total|amount paid|total amount",
    currency="currency code",
    reference="reference number|transaction id|utr|ref",
)
ADJUSTMENT = COMMERCIAL | aliases(
    note_number="note no|debit note no|credit note no",
    issue_date="date|note date",
    invoice_reference="invoice no|original invoice",
    reason="description",
    tax="tax amount",
)
STATEMENT = EVENT | aliases(
    transaction_date="date|txn date",
    description="narration|details",
    reference="ref|reference number|utr",
    debit="withdrawal",
    credit="deposit",
    balance="closing balance",
)

STRATEGIES: dict[Category, Strategy] = {
    "invoice": Strategy(
        ("invoice_number", "invoice_date", "seller", "total"),
        COMMERCIAL
        | aliases(
            reference="utr|payment reference",
            order_reference="po no|purchase order number",
            seller_account="seller bank account|supplier bank account",
            seller_ifsc="supplier ifsc",
            invoice_number="invoice no|invoice #|inv no",
            invoice_date="date|issue date",
            due_date="payment due",
            gstin="gstin no|seller gstin",
            subtotal="sub total|taxable value",
            cgst="cgst amount",
            sgst="sgst amount",
            igst="igst amount",
        ),
        "items",
        ITEMS,
    ),
    "purchase_order": Strategy(
        ("order_number", "order_date"),
        COMMERCIAL
        | aliases(
            order_number="order no|po no|po number|purchase order number", order_date="date|po date"
        ),
        "items",
        ITEMS,
    ),
    "delivery_challan": Strategy(
        ("challan_number", "dispatch_date"),
        aliases(
            challan_number="challan no|dc no",
            dispatch_date="date|challan date",
            recipient="deliver to|buyer",
            order_reference="po no|order number",
        ),
        "items",
        ITEMS,
    ),
    "bank_statement": Strategy(
        ("account_holder", "bank_name", "period", "transactions"),
        aliases(
            account="account number|account no|a/c no",
            ifsc="ifsc code",
            account_holder="account name|account holder name",
            bank_name="bank",
            period="statement period",
            currency="currency code",
        ),
        "transactions",
        STATEMENT,
    ),
    "credit_note": Strategy(("note_number", "issue_date", "total"), ADJUSTMENT, "items", ITEMS),
    "debit_note": Strategy(("note_number", "issue_date", "total"), ADJUSTMENT, "items", ITEMS),
    "receipt": Strategy(
        ("receipt_number", "amount"),
        PAYMENT | aliases(receipt_number="receipt no", payment_method="method|mode|payment mode"),
    ),
    "payment_proof": Strategy(
        ("reference", "amount"), PAYMENT | aliases(channel="payment method|mode|payment mode")
    ),
    "contract": Strategy(
        ("parties", "effective_date"),
        aliases(
            organization="organisation|company",
            individual="individual name",
            parties="party|party a|party b",
            terms="term|payment terms",
            effective_date="start date",
        ),
    ),
    "other": Strategy(("title",), aliases(title="document title")),
}
