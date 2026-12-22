import asyncio
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from test_reconciliation import data, invoice, payment

from app.schemas.reconciliation import Review
from app.services.assistant import Decision, Inquiry, investigate
from app.services.assistant_actions import Approvals
from app.services.financial_view import project
from app.services.reconciliation.settlement import reconcile


def ledger():
    return Review(
        version=1,
        digest="a" * 64,
        stale=False,
        history=[],
        result=reconcile(data(invoice(), payment(amount="60")), {}),
    )


def test_assistant_scope():
    review = ledger()
    view = project(review, "Review", "Buyer")
    assert view.cases[0].remaining == "100"
    assert view.rows[1].status == "Suggested"
    case = SimpleNamespace(
        id=uuid4(), workspace_id=uuid4(), title="Case", buyer_name="Buyer", status="open"
    )

    async def answer(text):
        return [
            e
            async for e in investigate(
                Inquiry(question=text, invoice="I1"), review, case, None, Approvals(), uuid4()
            )
        ][-1]

    assert not asyncio.run(answer("Why is INV-404 outstanding?")).amounts
    assert not asyncio.run(answer("Do not allocate this payment")).proposal
    result = asyncio.run(answer("Propose an allocation for invoice I1"))
    assert result.references and result.proposal and result.proposal.amount == "60"
    assert (result.proposal.before, result.proposal.after) == ("100", "40")
    listing = asyncio.run(answer("List all outstanding invoices"))
    assert listing.proposal is None
    assert [(item.invoice, item.balance) for item in listing.outstanding] == [("I1", "100")]
    assert "Unconfirmed" in listing.outstanding[0].evidence
    assert not asyncio.run(answer("List all outstanding invoices INV-404")).outstanding
    assert result.amounts["Signed balance"] == "100"
    assert result.amounts["Candidate payment · excluded"] == "60"
    review.stale = True
    with pytest.raises(HTTPException):
        project(review, "Review", "Buyer")


@pytest.mark.parametrize("approve", [True, False])
def test_bound_one_use(approve):
    service = Approvals()
    review = ledger()
    actor, workspace, case = uuid4(), uuid4(), uuid4()
    command = service.offer(actor, workspace, case, review, review.result.candidates[0].id)
    key = command.request_id
    with pytest.raises(ValidationError):
        Decision.model_validate({"proposal": key, "decision": "approve", "amount": "70"})
    store = Mock()
    store.review.return_value = SimpleNamespace(
        version=2, history=[SimpleNamespace(command=command, actor=actor)]
    )
    for scope in [(uuid4(), workspace, case), (actor, uuid4(), case), (actor, workspace, uuid4())]:
        with pytest.raises(HTTPException):
            service.decide(key, *scope, store, True)
    store.review.assert_not_called()
    assert service.decide(key, actor, workspace, case, store, approve) == (2 if approve else 0)
    with pytest.raises(HTTPException):
        service.decide(key, actor, workspace, case, store, True)
    assert store.review.call_count == int(approve)


def test_expiry(monkeypatch):
    review = ledger()
    service = Approvals()
    scope = uuid4(), uuid4(), uuid4()
    key = service.offer(*scope, review, review.result.candidates[0].id).request_id
    monkeypatch.setattr(
        "app.services.assistant_actions.monotonic", lambda: service.pending[key].expiry
    )
    with pytest.raises(HTTPException):
        service.decide(key, *scope, Mock(), True)
