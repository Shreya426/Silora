"""Only compare explicitly supplied operands within one document."""

import re
from decimal import Decimal, localcontext
from typing import Any

from app.schemas.document_intelligence.extraction import ValidationIssue

from .validation import AMOUNTS, normalize


def check_relationships(data: dict[str, Any]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    def report(path: str, code: str, message: str, index: int | None = None) -> None:
        issues.append(
            ValidationIssue(
                field_path=data["category"] + "." + path,
                code=code,
                explanation=message,
                row_index=index,
            )
        )

    def value(row: dict[str, Any], key: str) -> Any:
        return row.get(key, {}).get("normalized_value")

    def numbers(row: dict[str, Any]) -> dict[str, Decimal]:
        return {key: Decimal(value(row, key)) for key in AMOUNTS if value(row, key) is not None}

    start, end = value(data, "invoice_date"), value(data, "due_date")
    if start and end and end < start:
        report("due_date", "date_order", "Due date precedes invoice date.")
    currency = value(data, "currency")
    with localcontext() as ctx:
        ctx.prec = 48
        amounts = numbers(data)
        for key in amounts:
            prefix = re.match(
                r"^(INR|Rs\.?|₹|USD|EUR|GBP)", data[key]["raw_value"].strip(), re.IGNORECASE
            )
            if currency and prefix and normalize("currency", prefix[1]) != currency:
                report(key, "currency_mismatch", "Amount currency differs from declared currency.")
        taxes = None
        if {"cgst", "sgst"} <= amounts.keys():
            if amounts["cgst"] != amounts["sgst"]:
                report("sgst", "tax_split", "CGST and SGST differ. Verify the tax split.")
            taxes = amounts["cgst"] + amounts["sgst"]
        if "igst" in amounts:
            if amounts["igst"] and (amounts.get("cgst") or amounts.get("sgst")):
                report("igst", "tax_mix", "Both integrated and local taxes are nonzero.")
                taxes = None
            elif amounts["igst"] or taxes is None:
                taxes = amounts["igst"]
        if (
            taxes is not None
            and {"subtotal", "total"} <= amounts.keys()
            and amounts["subtotal"] + taxes != amounts["total"]
        ):
            report(
                "total",
                "total_mismatch",
                "Subtotal plus stated taxes differs from total. Check adjustments.",
            )
        items = data.get("items", [])
        lines = []
        for index, item in enumerate(items):
            line = numbers(item)
            if "amount" in line:
                lines.append(line["amount"])
            if {"quantity", "rate", "amount"} <= line.keys() and line["quantity"] * line[
                "rate"
            ] != line["amount"]:
                report(
                    "items.amount",
                    "line_amount",
                    "Quantity times rate differs from the line amount.",
                    index,
                )
        if (
            lines
            and len(lines) == len(items)
            and "subtotal" in amounts
            and sum(lines) != amounts["subtotal"]
        ):
            report("subtotal", "subtotal_mismatch", "Extracted line amounts differ from subtotal.")
        previous: dict[str, Decimal] = {}
        last_date = None
        for index, row in enumerate(data.get("transactions", [])):
            current = numbers(row)
            date = value(row, "transaction_date")
            if {"debit", "credit"} <= current.keys():
                debit, credit = current["debit"], current["credit"]
                if min(debit, credit) < 0 or bool(debit) == bool(credit):
                    report(
                        "transactions.debit",
                        "cash_direction",
                        "Expected one positive debit or credit and one zero.",
                        index,
                    )
                elif (
                    date
                    and last_date
                    and date >= last_date
                    and "balance" in previous
                    and "balance" in current
                    and previous["balance"] + credit - debit != current["balance"]
                ):
                    report(
                        "transactions.balance",
                        "balance_mismatch",
                        "Previous balance plus credit minus debit differs from balance.",
                        index,
                    )
            previous, last_date = current, date
    return issues
