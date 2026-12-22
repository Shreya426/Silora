import json
from pathlib import Path

import pytest

from app.integrations.document_engines.contracts import ParsedDocument
from app.services.document_intelligence.extraction import extract_document
from app.services.document_intelligence.validation import normalize

ROOT = Path(__file__).parent / "fixtures/document_intelligence"
SOURCE = json.loads((ROOT / "source.json").read_text(encoding="utf8"))
TRUTH = json.loads((ROOT / "ground_truth.json").read_text(encoding="utf8"))


def parsed(pages: list[list[str]]) -> ParsedDocument:
    return ParsedDocument.model_validate(
        {
            "pages": [
                {
                    "method": "docling_parse",
                    "blocks": [
                        {
                            "text": line,
                            "cells": line.split(" | ") if " | " in line else [],
                            "box": [0.1, 0.1, 0.9, 0.2],
                        }
                        for line in lines
                    ],
                }
                for lines in pages
            ]
        }
    )


@pytest.mark.parametrize("name", list(SOURCE))
def test_category(name: str) -> None:
    output = extract_document(parsed(SOURCE[name]))
    classification = output.result.classification
    assert (classification.category or classification.decision) == TRUTH[name]["category"]
    assert classification.confidence is None and classification.confidence_reason
    assert all(field.confidence is None and field.confidence_reason for field in output.fields)
    assert output.status == (
        "partially_completed"
        if name in {"ambiguous.pdf", "unknown.pdf", "invalid.pdf", "missing.pdf", "poor.jpg"}
        else "completed"
    )
    for field in output.fields:
        page = field.source_locator.page
        assert any(field.raw_value in text for text in SOURCE[name][page - 1])


@pytest.mark.parametrize(
    ("name", "key", "expected"),
    [
        ("invoice.pdf", "invoice.total", "11800"),
        ("invoice.pdf", "invoice.gstin", "27ABCDE1234F1Z5"),
        ("receipt.pdf", "receipt.reference", "RX123"),
        ("receipt.pdf", "receipt.payment_method", "UPI"),
        ("receipt.pdf", "receipt.amount", "750.50"),
        ("order.pdf", "purchase_order.order_number", "PO-109"),
        ("delivery.pdf", "delivery_challan.challan_number", "DC-103"),
        ("credit.pdf", "credit_note.note_number", "CN-24"),
        ("debit.pdf", "debit_note.tax", "18"),
        ("transfer.pdf", "payment_proof.channel", "NEFT"),
        ("contract.pdf", "contract.effective_date", "2026-12-01"),
    ],
)
def test_expected_values(name: str, key: str, expected: str) -> None:
    result = extract_document(parsed(SOURCE[name]))
    assert (
        next(field for field in result.fields if field.fact_type == key).normalized_value
        == expected
    )


def test_grouped_rows_and_page_provenance() -> None:
    invoice = extract_document(parsed(SOURCE["invoice.pdf"]))
    assert [
        (f.row_index, f.normalized_value)
        for f in invoice.fields
        if f.fact_type == "invoice.items.product"
    ] == [(0, "Paper"), (1, "Ink")]
    total = next(f for f in invoice.fields if f.fact_type == "invoice.total")
    assert total.raw_value == "INR 11,800" and total.source_locator.page == 2
    bank = extract_document(parsed(SOURCE["statement.pdf"]))
    assert [
        (f.row_index, f.normalized_value)
        for f in bank.fields
        if f.fact_type == "bank_statement.transactions.credit"
    ] == [(0, "0"), (1, "500")]


def test_invalid_and_conflicting_values() -> None:
    output = extract_document(parsed(SOURCE["invalid.pdf"]))
    assert {i.code for i in output.result.validation_errors} == {"invalid_value", "conflict"}
    assert [f.raw_value for f in output.fields if f.normalized_value is None] == [
        "31-02-2026",
        "12,34.100",
        "Alpha",
        "Beta",
    ]
    assert "invoice_date" in extract_document(parsed(SOURCE["missing.pdf"])).result.missing_fields
    assert normalize("total", "₹9,99,99,999.95") == "99999999.95"
    assert normalize("invoice_date", "15 Dec 2026") == "2026-12-15"
    with pytest.raises(ValueError):
        normalize("currency", "XYZ")


def test_document_integrity():
    from copy import deepcopy

    from pydantic import ValidationError

    from app.schemas.document_intelligence.processing import Publication

    invoice = deepcopy(SOURCE["invoice.pdf"])
    invoice[0][-1] = "Ink | 1 | 4000 | 4100"
    invoice[1] = [
        "Subtotal: 10000",
        "CGST: 900",
        "SGST: 800",
        "Total: USD 11800",
        "Due Date: 2026-12-01",
    ]
    result = extract_document(parsed(invoice))
    assert {
        "date_order",
        "line_amount",
        "subtotal_mismatch",
        "tax_split",
        "total_mismatch",
        "currency_mismatch",
    } <= {x.code for x in result.result.validation_errors}
    obj = result.model_dump()
    obj["fields"][0]["source_locator"]["page"] = 3
    with pytest.raises(ValidationError):
        Publication.model_validate(obj)
    bank = deepcopy(SOURCE["statement.pdf"])
    bank[0][-1] = "15/12/2026 | Transfer | REF456 | 0 | 500 | 8400"
    bank[0].append("16/12/2026 | Transfer | REF457 | 10 | 20 | 8410")
    assert {i.code for i in extract_document(parsed(bank)).result.validation_errors} == {
        "balance_mismatch",
        "cash_direction",
    }


def test_other_document_and_duplicate_sources():
    output = extract_document(parsed([["Other document", "Title: Synthetic", "Title: Synthetic"]]))
    assert output.result.classification.category == "other"
    assert output.result.validation_errors[0].code == "duplicate"
    assert len(output.fields) == 2
