import pytest
from pydantic import ValidationError

from app.services.governance.detection import Detector
from app.services.governance.entities import observations, repeated_aliases
from app.services.governance.normalization import canonicalize
from app.services.governance.policy import GovernancePolicy, Sensitivity, classify
from app.services.governance.redaction import Redactor


def test_boundaries():
    assert classify("PAN", "company") == Sensitivity.BUSINESS
    assert classify("PAN", "personal") == Sensitivity.PERSONAL
    assert classify("ACCOUNT", "") == Sensitivity.UNCERTAIN
    with pytest.raises(ValidationError):
        GovernancePolicy.model_validate({"outbound": True})


@pytest.fixture(scope="module")
def detector():
    return Detector()


def test_sensitive_spans(detector):
    text = "Company GSTIN: 27ABCDE1234F1Z5\nPersonal PAN: ABCPE1234F\nAadhaar: XXXX XXXX 4321\nAccount No: 123456789012\nHome address: 12 Synthetic Road\nEmail: a@example.invalid\nPhone: +91 98765 43210\nIFSC: TEST0000001\nName: Synthetic Person\nSalary: INR 400"
    hits = detector.detect(text)
    assert {
        "PAN",
        "GSTIN",
        "ACCOUNT",
        "EMAIL",
        "PHONE",
        "AADHAAR",
        "RESIDENTIAL_ADDRESS",
        "IFSC",
        "PERSON",
        "PERSONAL_FINANCE",
    } <= {h.entity for h in hits}
    assert len({(h.entity, h.start, h.end) for h in hits}) == len(hits)
    assert all(h.confidence is None and text[h.start : h.end] for h in hits)
    assert not any(
        h.entity in {"PAN", "PHONE", "ACCOUNT"}
        for h in detector.detect("Invoice 2200 · 15-12-2026")
    )


@pytest.mark.parametrize(
    "category",
    [
        "invoice",
        "receipt",
        "bank_statement",
        "contract",
        "credit_note",
        "debit_note",
        "purchase_order",
        "payment_proof",
        "delivery_challan",
        "other",
    ],
)
def test_all_categories_preserve_offsets(detector, category):
    page = f"{category}\nCompany GSTIN: 27ABCDE1234F1Z5\nEmail: synthetic@example.invalid"
    hits = detector.detect(page)
    assert any(h.entity == "GSTIN" and page[h.start : h.end] == "27ABCDE1234F1Z5" for h in hits)
    assert any(h.entity == "PAN" and h.status == "overlap" for h in hits)
    assert any(h.entity == "EMAIL" for h in hits)


def test_account_context(detector):
    hits = detector.detect("Corporate account: 456789012345")
    assert any(h.entity == "ACCOUNT" and h.sensitivity == "business_sensitive" for h in hits)
    assert not any(h.entity == "AADHAAR" for h in hits)


def test_model_context_and_bounds(detector):
    assert any(
        hit.recognizer == "en_core_web_sm" for hit in detector.detect("John Smith went to London.")
    )
    with pytest.raises(ValueError, match="privacy limit"):
        detector.detect("x" * 100001)


@pytest.mark.parametrize("mode", ["mask", "label"])
def test_redaction_union(detector, mode):
    source = "Invoice\nGSTIN: 27ABCDE1234F1Z5\nEmail: private@example.invalid\nSecretUnlabelled"
    hits = detector.detect(source)
    result = Redactor(GovernancePolicy(mode=mode)).render(source, hits, 1)
    assert len(result.mapping) == 2
    for raw in ["ABCDE1234F", "private", "SecretUnlabelled"]:
        assert raw not in result.model_dump_json()
    for span in result.mapping:
        view = result.preview[span.output_start : span.output_end]
        assert view.startswith("[" if mode == "label" else "*")
    assert "private" in source
    with pytest.raises(ValueError, match="span"):
        Redactor(GovernancePolicy()).render("", hits, 1)


@pytest.mark.parametrize(
    ("key", "raw", "expected"),
    [
        ("date", "2026-12-15", "2026-12-15"),
        ("invoice_date", "15/12/2026", "2026-12-15"),
        ("amount", "INR 1,23,456.70", "123456.70"),
        ("quantity", "2.000001", "2.000001"),
        ("number", "1,200", "1200"),
        ("currency", "₹", "INR"),
        ("unit", "kilograms", "kg"),
        ("pan", "abcde 1234f", "ABCDE1234F"),
        ("gstin", "27abcde1234f1z5", "27ABCDE1234F1Z5"),
        ("aadhaar", "2345-6789-0123", "234567890123"),
        ("seller", "  Example   Store ", "Example Store"),
    ],
)
def test_idempotent(key, raw, expected):
    item = canonicalize(key, raw)
    assert item.value == expected
    assert canonicalize(key, item.value) == item


@pytest.mark.parametrize(
    ("field", "raw", "status"),
    [
        ("invoice_date", "02/03/2025", "ambiguous"),
        ("invoice_date", "31/02/2026", "invalid"),
        ("currency", "", "missing"),
        ("unit", "box", "ambiguous"),
        ("amount", "12.345", "invalid"),
        ("pan", "123", "invalid"),
    ],
)
def test_abstention(field, raw, status):
    value = canonicalize(field, raw)
    assert value.status == status and value.value is None


def test_entity_aliases():
    data = [
        canonicalize("invoice.seller", "ABC, Traders"),
        canonicalize("invoice.buyer", "abc traders"),
        canonicalize("invoice.gstin", "27ABCDE1234F1Z5"),
    ]
    assert observations(data)[0].identifier is None
    candidates = observations(data, explicit_seller_gstin=True)
    assert candidates[0].identifier and candidates[1].identifier is None
    assert repeated_aliases(candidates) == ["abc traders"]
    assert repeated_aliases(candidates * 40) == ["abc traders"]
    assert len(candidates) == 2


def test_wire_preview_rejects_raw_content():
    from app.schemas.governance import PrivacyPreview

    with pytest.raises(ValidationError):
        PrivacyPreview.model_validate(
            {
                "status": "ready",
                "pages": [
                    {
                        "page": 1,
                        "preview": "private@example.invalid",
                        "detections": [],
                        "mapping": [],
                    }
                ],
            }
        )


def test_bank_account_requires_branch():
    account = canonicalize("bank_statement.account", "0012 3456")
    assert observations([account]) == []
    assert (
        observations([account, canonicalize("bank_statement.ifsc", "TEST0000001")])[0].identifier
        == "TEST0000001/00123456"
    )


def test_corrected_projection():
    from app.services.governance.pipeline import GovernancePipeline
    from app.services.governance.policy import GovernancePolicy

    pipeline = GovernancePipeline(GovernancePolicy())
    source = {
        "version": 2,
        "revision": 4,
        "fields": [
            {
                "fact": "f",
                "path": "invoice.email",
                "value": "example@example.invalid",
                "row": None,
                "revision": 4,
                "conflict": False,
            }
        ],
    }
    result = pipeline.regenerate(source)
    assert result == pipeline.regenerate(source)
    assert result["canonical"][0]["value"] == "example@example.invalid"
    assert "example@" not in str(result["protected_fields"])
    assert result["protected_fields"][0]["field"]["detections"][0]["entity"] == "EMAIL"


def test_failed_audit_blocks_read():
    from unittest.mock import Mock
    from uuid import uuid4

    from fastapi import HTTPException

    from app.repositories.governance import GovernanceRepository

    db = Mock()
    db.send.return_value = (False, None)
    with pytest.raises(HTTPException) as error:
        GovernanceRepository(db, uuid4()).audit(uuid4(), None)
    assert error.value.status_code == 503


def test_denied_audit_no_path_or_body(monkeypatch):
    import json
    import logging
    from uuid import uuid4

    from fastapi import FastAPI, HTTPException
    from fastapi.testclient import TestClient

    from app.services.access_audit import AccessAudit

    app = FastAPI()
    app.add_middleware(AccessAudit)

    @app.get("/workspaces/{workspace_id}")
    def protected():
        raise HTTPException(403)

    log = []
    monkeypatch.setattr(logging.getLogger("silora.access"), "info", log.append)
    purpose = str(uuid4())
    with TestClient(app) as client:
        response = client.get(
            "/workspaces/private@example.invalid?secret=value", headers={"x-purpose-id": purpose}
        )
    event = json.loads(log[0])
    assert event["status"] == 403 and event["purpose_id"] == purpose
    assert event["request_id"] == response.headers["x-request-id"]
    assert "example" not in log[0] and "secret" not in log[0]


def test_explicit_business_label():
    from app.services.governance.detection import IndianEvidenceRecognizer

    assert not IndianEvidenceRecognizer().analyze("Business name: Example Trading Ltd", ["PERSON"])
