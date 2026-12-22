import re
from datetime import datetime
from decimal import Decimal

from pydantic import ValidationError

from app.schemas.document_intelligence.payloads import (
    Currency,
    DateValue,
    Invoice,
    Money,
    Quantity,
    Text,
)

DATES = {
    "invoice_date",
    "due_date",
    "dispatch_date",
    "payment_date",
    "effective_date",
    "issue_date",
    "transaction_date",
    "order_date",
}
AMOUNTS = {
    "fee",
    "amount",
    "total",
    "subtotal",
    "rate",
    "cgst",
    "sgst",
    "igst",
    "tax",
    "balance",
    "credit",
    "debit",
    "quantity",
}
NUMBER = re.compile(
    r"(?:(?:INR|Rs\.?|₹|USD|EUR|GBP)\s*)?([+-]?(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d+)?)",
    re.IGNORECASE,
)


def normalize(field: str, raw: str) -> str:
    value = raw.strip()
    if field in DATES:
        for pattern in (
            "%Y-%m-%d",
            "%d-%m-%Y",
            "%d/%m/%Y",
            "%d.%m.%Y",
            "%d %b %Y",
            "%d %B %Y",
            "%d-%b-%Y",
        ):
            try:
                return datetime.strptime(value, pattern).date().isoformat()
            except ValueError:
                continue
        raise ValueError("invalid date")
    if field in AMOUNTS:
        match = NUMBER.fullmatch(value)
        if (
            not match
            or len(value) > 64
            or len(match[1].partition(".")[2]) > (6 if field == "quantity" else 2)
            or (field == "quantity" and match[0] != match[1])
        ):
            raise ValueError("invalid number")
        return format(Decimal(match[1].replace(",", "")), "f")
    if field == "currency":
        code = {"₹": "INR", "RS.": "INR", "RS": "INR"}.get(value.upper(), value.upper())
        if code not in {
            "INR",
            "USD",
            "EUR",
            "GBP",
            "AED",
            "SGD",
            "JPY",
            "AUD",
            "CAD",
            "CHF",
            "CNY",
            "HKD",
            "NZD",
            "SAR",
            "BDT",
            "NPR",
            "LKR",
        }:
            raise ValueError("unsupported currency")
        return code
    return value.upper() if field == "gstin" else value


def validate_value(field: str, source: dict[str, object]) -> tuple[dict[str, object], bool]:
    data = {**source, "normalized_value": None}
    try:
        data["normalized_value"] = normalize(field, str(source["raw_value"]))
        if field == "gstin":
            Invoice.model_validate({"category": "invoice", "gstin": data})
        elif field in DATES:
            DateValue.model_validate(data)
        elif field == "currency":
            Currency.model_validate(data)
        elif field == "quantity":
            Quantity.model_validate(data)
        elif field in AMOUNTS:
            Money.model_validate(data)
        else:
            Text.model_validate(data)
    except (ValidationError, ValueError):
        data["normalized_value"] = None
        return data, False
    return data, True
