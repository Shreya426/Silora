import json
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.repositories.document_intelligence.document_classification_repository import (
    DocumentClassificationRepository,
)
from app.repositories.document_intelligence.document_extraction_repository import (
    DocumentExtractionRepository,
)
from app.repositories.document_intelligence.document_extraction_review_repository import (
    DocumentExtractionReviewRepository,
)
from app.repositories.document_intelligence.document_processing_repository import (
    DocumentProcessingRepository,
)
from app.repositories.postgrest import Postgrest
from app.schemas.document_intelligence.classification import DocumentClassification
from app.schemas.document_intelligence.extraction import ExtractionResult
from app.schemas.document_intelligence.jobs import ProcessingJob, ProcessingRequest
from app.schemas.document_intelligence.payloads import BankStatement, Invoice
from app.schemas.document_intelligence.review import FieldReview, VersionReview


def value(raw: str, normalized: object) -> dict[str, object]:
    return {
        "raw_value": raw,
        "normalized_value": normalized,
        "confidence_reason": "Engine did not supply a score",
        "source_locator": {"kind": "page", "page": 1, "span": [15, 28]},
        "extraction_method": "native_text",
    }


def test_exact_invoice_provenance() -> None:
    payload = Invoice.model_validate(
        {
            "category": "invoice",
            "total": value("₹11,800", "11800.00"),
            "invoice_date": value("15-12-2026", "2026-12-15"),
            "items": [{"quantity": value("2", "2")}],
        }
    )
    assert payload.total and payload.total.normalized_value == Decimal("11800.00")
    assert payload.total.raw_value == "₹11,800" and payload.total.confidence is None
    assert payload.invoice_date and str(payload.invoice_date.normalized_value) == "2026-12-15"
    assert payload.items[0].quantity and payload.items[0].quantity.normalized_value == 2
    assert payload.gstin is None


@pytest.mark.parametrize(
    "name,normalized",
    [
        ("invoice_date", "2026-02-30"),
        ("invoice_date", 1),
        ("total", 10.2),
        ("total", "10.009"),
        ("total", "NaN"),
        ("currency", "inr"),
        ("gstin", "unverified"),
        ("debit", "1"),
    ],
)
def test_invalid_invoice_fields(name: str, normalized: object) -> None:
    with pytest.raises(ValidationError):
        Invoice.model_validate({"category": "invoice", name: value("raw", normalized)})


@pytest.mark.parametrize(
    "locator",
    [
        {},
        {"kind": "page", "page": 0},
        {"kind": "page", "page": 1, "span": [5, 3]},
        {"kind": "cell", "row": 1, "column": 0},
        {"kind": "page", "page": 1, "box": [0, 0, 2, 2]},
    ],
)
def test_invalid_provenance(locator: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Invoice.model_validate(
            {"category": "invoice", "total": {**value("one", "1"), "source_locator": locator}}
        )


@pytest.mark.parametrize(
    "invalid",
    [
        {},
        {"confidence": -1},
        {"confidence": "1.01"},
        {"confidence_reason": "  "},
        {"confidence": 0, "confidence_reason": "unknown"},
        {"confidence": 1, "category": "invoice"},
    ],
)
def test_classification_requires_unambiguous_confidence(invalid: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        DocumentClassification.model_validate({"decision": "unknown", **invalid})


@pytest.mark.parametrize(
    "category",
    [
        "invoice",
        "bank_statement",
        "receipt",
        "purchase_order",
        "delivery_challan",
        "credit_note",
        "debit_note",
        "payment_proof",
        "contract",
        "other",
    ],
)
def test_discriminated_payload(category: str) -> None:
    result = ExtractionResult.model_validate(
        {
            "schema_version": 1,
            "classification": {"decision": "known", "category": category, "confidence": "0.85"},
            "payload": {"category": category},
            "missing_fields": ["reference"],
            "validation_errors": [{"field_path": "reference", "code": "missing"}],
        }
    )
    assert result.payload and result.payload.category == category
    assert result.missing_fields == ["reference"]


def test_ambiguous_document_and_wrong_payload() -> None:
    sample = {
        "schema_version": 1,
        "classification": {"decision": "ambiguous", "confidence_reason": "conflicting headings"},
    }
    assert ExtractionResult.model_validate(sample).payload is None
    with pytest.raises(ValidationError):
        ExtractionResult.model_validate({**sample, "payload": {"category": "invoice"}})
    statement = BankStatement.model_validate(
        {"category": "bank_statement", "transactions": [{"credit": value("0", "0")}]}
    )
    assert statement.transactions[0].debit is None and statement.transactions[0].credit is not None


def test_review_contracts() -> None:
    data = {
        "extraction_id": uuid4(),
        "expected_revision": 0,
        "action": "corrected",
        "fact_id": uuid4(),
    }
    for change in [
        {},
        {"new_value": "  "},
        {"new_value": "11800.00", "reviewer_id": uuid4()},
        {"action": "accepted", "new_value": "1"},
    ]:
        with pytest.raises(ValidationError):
            FieldReview.model_validate({**data, **change})


def test_scoped_repositories() -> None:
    workspace, document, job, extraction, actor = (uuid4() for _ in range(5))
    request_key = uuid4()
    now = datetime.now(UTC).isoformat()
    scope = {"workspace_id": str(workspace), "document_id": str(document), "case_id": str(uuid4())}
    job_data = {
        **scope,
        "id": str(job),
        "request_key": str(request_key),
        "pipeline_version": "v1",
        "requested_by": str(actor),
        "source_sha256": "a" * 64,
        "status": "pending",
        "attempt_count": 0,
        "max_attempts": 3,
        "next_attempt_at": now,
        "started_at": None,
        "finished_at": None,
        "error_code": None,
        "created_at": now,
        "updated_at": now,
    }
    with pytest.raises(ValidationError):
        ProcessingJob.model_validate({**job_data, "status": "completed"})

    def boundary(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            body = json.loads(request.content)
            assert body["p_workspace"] == str(workspace) and body["p_document"] == str(document)
            assert "reviewer_id" not in body
            if request.url.path.endswith("review_document_extraction"):
                assert body["p_expected"] == 0 and body["p_extraction"] == str(extraction)
                return httpx.Response(200, json=1)
            return httpx.Response(200, json=str(job))
        params = request.url.params
        assert params["workspace_id"] == f"eq.{workspace}"
        assert params["document_id"] == f"eq.{document}"
        if request.url.path.endswith("document_processing_jobs"):
            assert "lease_owner" not in params["select"]
            return httpx.Response(200, json=[job_data])
        if request.url.path.endswith("document_classifications"):
            return httpx.Response(
                200,
                json=[
                    {
                        **scope,
                        "extraction_id": str(extraction),
                        "decision": "unknown",
                        "confidence_reason": "no indicators",
                        "created_at": now,
                        "updated_at": now,
                    }
                ],
            )
        return httpx.Response(200, json=[])

    with httpx.Client(
        base_url="https://synthetic.invalid/", transport=httpx.MockTransport(boundary)
    ) as client:
        db = Postgrest(client, actor)
        jobs = DocumentProcessingRepository(db, workspace)
        assert (
            jobs.enqueue(
                document, ProcessingRequest(request_key=request_key, pipeline_version="v1")
            )
            == job
        )
        assert jobs.history(document)[0].id == job
        assert jobs.attempts(document, job) == []
        assert jobs.cancel(document, job) == job
        assert (
            DocumentClassificationRepository(db, workspace).get(document, extraction).category
            is None
        )
        results = DocumentExtractionRepository(db, workspace)
        assert results.versions(document) == [] and results.fields(document, extraction) == []
        reviews = DocumentExtractionReviewRepository(db, workspace)
        assert (
            reviews.append(
                document,
                VersionReview(extraction_id=extraction, expected_revision=0, action="confirmed"),
            )
            == 1
        )
        assert (
            reviews.corrections(document, extraction) == []
            and reviews.decisions(document, extraction) == []
        )


@pytest.mark.parametrize("status", [403, 409, 503])
def test_database_error_boundary(status: int) -> None:
    with httpx.Client(
        base_url="https://synthetic.invalid/",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(status, text="sensitive detail")
        ),
    ) as client:
        with pytest.raises(HTTPException) as error:
            DocumentProcessingRepository(Postgrest(client, uuid4()), uuid4()).history(uuid4())
        assert error.value.status_code == status and "sensitive" not in error.value.detail
