"""Observe entities without merging them or inferring ownership."""

import re

import polars as pl

from app.schemas.governance import CanonicalValue as Canonical
from app.schemas.governance import Entity as Observation

ROLES = {
    "buyer": "customer",
    "customer": "customer",
    "seller": "supplier",
    "supplier": "supplier",
    "vendor": "vendor",
    "payer": "party",
    "recipient": "party",
    "account_holder": "party",
    "parties": "party",
    "bank_name": "bank",
    "account": "account",
    "organization": "organization",
    "individual": "individual",
}


def alias_key(value: str) -> str:
    return " ".join(re.findall(r"\w+", value.casefold()))


def observations(
    values: list[Canonical], *, explicit_seller_gstin: bool = False
) -> list[Observation]:
    result = []
    identifiers = {item.path: item.value for item in values if item.status == "valid"}
    for item in values:
        field = item.path.split(".")[-1]
        if field not in ROLES or not item.value or item.status != "valid":
            continue
        alias = alias_key(item.value)
        if not alias:
            continue
        # Only the explicit Phase 4 seller GSTIN field belongs to the seller.
        pointer = (
            "invoice.gstin" if explicit_seller_gstin and item.path == "invoice.seller" else None
        )
        identifier = identifiers.get(pointer) if pointer else None
        if field == "account":
            pointer = "bank_statement.ifsc"
            branch = identifiers.get(pointer)
            identifier = branch + "/" + item.value if branch else None
            if not branch:
                # Unscoped account numbers are not stable entity identifiers.
                continue
        result.append(
            Observation.model_validate(
                {
                    "path": item.path,
                    "row": item.row,
                    "kind": ROLES[field],
                    "display": item.value,
                    "alias": identifier if field == "account" else alias,
                    "identifier": identifier,
                    "identifier_path": pointer if identifier else None,
                }
            )
        )
    return result


def repeated_aliases(items: list[Observation]) -> list[str]:
    if len(items) < 2:
        return []
    keys = [i.alias for i in items]
    if len(keys) < 64:
        from collections import Counter

        return sorted(name for name, count in Counter(keys).items() if count > 1)
    frame = pl.DataFrame({"alias": keys})
    return sorted(frame.group_by("alias").len().filter(pl.col("len") > 1)["alias"].to_list())
