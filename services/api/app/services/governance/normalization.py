"""Canonical, exact, non-destructive derived values."""

import re
import unicodedata
from decimal import Decimal
from typing import Literal

from pydantic import TypeAdapter

from app.schemas.document_intelligence.payloads import Money, Quantity
from app.schemas.document_intelligence.processing import MachineField
from app.schemas.governance import CanonicalValue as Canonical
from app.services.document_intelligence.validation import AMOUNTS, DATES, normalize

from .detection import GSTIN, PAN, RULES

MONEY: TypeAdapter[Decimal | None] = TypeAdapter(
    Money.model_fields["normalized_value"].rebuild_annotation()
)
QUANTITY: TypeAdapter[Decimal | None] = TypeAdapter(
    Quantity.model_fields["normalized_value"].rebuild_annotation()
)


UNITS = {
    "kilogram": "kg",
    "kilograms": "kg",
    "kg": "kg",
    "grams": "g",
    "g": "g",
    "pieces": "pcs",
    "pcs": "pcs",
    "litres": "L",
    "l": "L",
}
IDS = {"pan": PAN, "gstin": GSTIN, "ifsc": RULES["IFSC"], "aadhaar": r"[2-9]\d{11}"}


def canonicalize(
    path: str, raw: str, row: int | None = None, *, conflict: bool = False
) -> Canonical:
    name = path.split(".")[-1]
    cleaned = " ".join(unicodedata.normalize("NFC", raw).split())

    def result(
        value: str | None,
        rule: str,
        status: Literal["valid", "ambiguous", "invalid", "missing", "conflicting"] = "valid",
        reason: str | None = None,
    ) -> Canonical:
        return Canonical(
            path=path, row=row, transformation=rule, value=value, status=status, reason=reason
        )

    if conflict or name == "candidate":
        return result(None, "abstain", "conflicting", "Multiple source candidates")
    if not cleaned:
        return result(None, "abstain", "missing", "Empty input")
    if name == "seller_ifsc":
        name = "ifsc"
    if name in {"account", "seller_account"}:
        compact = re.sub(r"[ -]", "", cleaned)
        if not re.fullmatch("[0-9]{6,24}", compact):
            return result(None, "account", "ambiguous", "Masked or unsupported account format")
        return result(compact, "account")
    if name in IDS:
        compact = re.sub(r"[ -]", "", cleaned).upper()
        if not re.fullmatch(IDS[name], compact, re.ASCII):
            return result(None, "identifier", "invalid", "Identifier format")
        return result(compact, "identifier")
    if name == "unit":
        unit = UNITS.get(cleaned.casefold())
        return (
            result(unit, "explicit_unit")
            if unit
            else result(None, "explicit_unit", "ambiguous", "Unrecognized unit")
        )
    if name == "date":
        name = "invoice_date"
    if name in DATES:
        match = re.fullmatch(r"(\d{1,2})[./-](\d{1,2})[./-]\d{4}", cleaned)
        if (
            match
            and 1 <= int(match[1]) <= 12
            and 1 <= int(match[2]) <= 12
            and int(match[1]) != int(match[2])
        ):
            return result(None, "date", "ambiguous", "Day and month order unclear")
    if name in DATES | AMOUNTS | {"currency", "number"}:
        field = "quantity" if name == "number" else name
        try:
            normalized = normalize(field, cleaned)
            if field in AMOUNTS:
                (QUANTITY if field == "quantity" else MONEY).validate_python(normalized)
        except ValueError:
            return result(None, "phase4." + field, "invalid", "Unsupported format or precision")
        return result(normalized, "phase4." + field)
    return result(cleaned, "unicode_whitespace")


def normalize_fields(fields: list[MachineField], conflicts: set[str]) -> list[Canonical]:
    return [
        canonicalize(f.fact_type, f.raw_value, f.row_index, conflict=f.fact_type in conflicts)
        for f in fields
    ]
