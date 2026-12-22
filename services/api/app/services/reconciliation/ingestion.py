"""Project only reviewed, valid fields into financial values."""

import re
from datetime import date
from decimal import Decimal

from app.schemas.reconciliation import Inputs, Record, Source

from . import ReviewError

DATES = (
    "invoice_date",
    "payment_date",
    "transaction_date",
    "issue_date",
    "order_date",
    "dispatch_date",
    "effective_date",
)
PAYMENTS = {"bank_statement", "payment_proof", "receipt"}
ADJUSTMENTS = {"credit_note", "debit_note"}
SUPPORT = {"purchase_order", "delivery_challan", "contract", "other"}


def project(source: Source, row: int | None) -> Record:
    fields = [
        f
        for f in source.fields
        if (f.row is None or f.row == row)
        and not f.path.endswith((".seller_account", ".seller_ifsc"))
    ]
    record = Record(
        id=f"{source.extraction}:{row if row is not None else 'doc'}",
        document=source.document,
        extraction=source.extraction,
        version=source.version,
        revision=source.revision,
        category=source.category,
        row=row,
        fields=fields,
        missing=source.missing,
        kind="invalid",
    )
    if not source.confirmed or not source.ready:
        record.issues.append("unconfirmed" if not source.confirmed else "governance_unavailable")
        return record
    values = {}
    for fact in fields:
        key = fact.path.split(".")[-1]
        if key == "candidate":
            continue
        if fact.status != "valid" or not fact.value:
            record.issues.append(f"{key}_{fact.status}")
        else:
            values[key] = fact.value
    record.currency = values.get("currency")
    record.reference = values.get("reference")
    record.original_reference = values.get("original_reference")
    record.invoice_refs = [
        x.strip()
        for x in re.split("[,;]", values.get("invoice_reference", values.get("invoice_number", "")))
        if x.strip()
    ]
    for key in DATES:
        if key in values:
            record.date_value = date.fromisoformat(values[key])
            break
    if source.category in SUPPORT:
        record.kind = "support"
        return record
    key = "total"
    if source.category in PAYMENTS:
        key = "amount"
        if source.category == "bank_statement":
            sides = [k for k in ("debit", "credit") if k in values and Decimal(values[k]) != 0]
            if len(sides) != 1:
                record.issues.append("ambiguous_direction")
            else:
                key = record.direction = sides[0]
        elif "direction" in values:
            record.direction = values["direction"].casefold()
            if record.direction not in ("credit", "debit"):
                record.issues.append("invalid_direction")
        event = values.get("event_type", "").casefold()
        if event in ("reversal", "refund"):
            record.kind = "refund" if event == "refund" else "reversal"
            if not record.original_reference or not record.direction:
                record.issues.append("incomplete_return")
        elif (
            event not in ("payment", "transfer", "")
            or record.original_reference
            or re.search(
                r"\b(refund|reversal|reversed|chargeback|returned)\b",
                values.get("description", ""),
                re.IGNORECASE,
            )
        ):
            record.issues.append("unclear_event_type")
        else:
            record.kind = "payment"
    elif source.category == "invoice":
        record.kind = "invoice"
    elif source.category in ADJUSTMENTS:
        record.kind = "credit_note" if source.category == "credit_note" else "debit_note"
    else:
        record.issues.append("unknown_category")
    if not record.currency:
        record.issues.append("missing_currency")
    for component in (key, "fee"):
        if component not in values:
            if component == key:
                record.issues.append("missing_amount")
            continue
        value = Decimal(values[component])
        if value <= 0 or (record.currency == "JPY" and value != value.to_integral_value()):
            record.issues.append("invalid_amount")
            continue
        fact = next(f for f in fields if f.path.split(".")[-1] == component)
        prefix = re.match(r"(?i)^\s*(INR|USD|EUR|GBP|Rs\.?|₹)", fact.raw)
        if prefix and not fact.correction:
            code = prefix[1].upper()
            if ("INR" if code in {"RS", "RS.", "₹"} else code) != record.currency:
                record.issues.append("conflicting_currency")
        if component == "fee":
            record.fee = value
        else:
            record.amount = value
    return record


def ingest(inputs: Inputs) -> list[Record]:
    result: list[Record] = []
    for source in inputs.documents:
        rows = sorted(
            {f.row for f in source.fields if f.row is not None and ".transactions." in f.path}
        )
        if len(result) + max(1, len(rows)) > 250:
            raise ReviewError("Case exceeds 250 records. Narrow the evidence set.")
        if source.category == "bank_statement" and rows:
            for row in rows:
                result.append(project(source, row))
        else:
            result.append(project(source, None))
    return sorted(result, key=lambda r: r.id)
