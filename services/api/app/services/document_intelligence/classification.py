from __future__ import annotations

import re

from app.integrations.document_engines.contracts import ParsedDocument
from app.schemas.document_intelligence.classification import Category, DocumentClassification

METHOD = "headings-labels-v1"
HEADINGS: dict[Category, str] = {
    "invoice": r"(?:(?:tax|sales|purchase|commercial|proforma) )?invoice",
    "receipt": r"(?:(?:payment|cash|sales) )?receipt",
    "bank_statement": r"(?:bank|account) statement|statement of account",
    "purchase_order": r"purchase order",
    "delivery_challan": r"delivery (?:challan|note)",
    "credit_note": r"credit note",
    "debit_note": r"debit note",
    "payment_proof": r"payment (?:proof|confirmation)|proof of payment|(?:upi|neft|imps) (?:transfer|payment)",
    "contract": r"(?:(?:service|sales|supply|business|purchase) )?(?:agreement|contract)",
    "other": r"other document",
}
SIGNATURES: dict[Category, tuple[str, ...]] = {
    "invoice": ("invoice number", "invoice date"),
    "receipt": ("receipt number", "payment date"),
    "purchase_order": ("order number", "order date"),
    "delivery_challan": ("challan number", "dispatch date"),
    "bank_statement": ("account holder", "statement period"),
    "payment_proof": ("utr", "payment method"),
    "contract": ("effective date", "terms", "party"),
}


def classify_document(document: ParsedDocument) -> DocumentClassification:
    candidates: dict[Category, str] = {}
    labels = set()
    for page in document.pages:
        for index, block in enumerate(page.blocks):
            text = " ".join(block.text.casefold().split())
            if index < 6 and len(text) < 100:
                for category, pattern in HEADINGS.items():
                    if re.fullmatch(pattern, text.strip(" :.-")):
                        candidates[category] = f"heading:{category}"
            if ":" in text:
                labels.add(re.sub(r" no\.?$", " number", text.split(":", 1)[0].strip()))
            if {"debit", "credit", "balance"}.issubset({c.strip().lower() for c in block.cells}):
                candidates["bank_statement"] = "columns:debit_credit_balance"
    if not candidates:
        for category, signature in SIGNATURES.items():
            if set(signature) <= labels:
                candidates[category] = f"labels:{category}"
    return DocumentClassification(
        decision="known" if len(candidates) == 1 else ("ambiguous" if candidates else "unknown"),
        category=next(iter(candidates)) if len(candidates) == 1 else None,
        indicators=list(candidates.values()),
        confidence_reason="Deterministic rules have no calibrated probability",
    )
