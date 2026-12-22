"""Synthetic ground truth. Amounts are strings including the expected residuals."""

from decimal import Decimal
from statistics import median
from time import perf_counter_ns
from uuid import UUID

import pytest
from pydantic import ValidationError

from app.schemas.reconciliation import Command, Fact, IdentityLink, Inputs, Source
from app.services.reconciliation.settlement import reconcile


def source(index, category, **values):
    fields = []
    for i, (key, value) in enumerate(values.items()):
        if value is None:
            continue
        row = 0 if category == "bank_statement" and key != "currency" else None
        fields.append(
            Fact(
                id=UUID(int=index * 100 + i),
                path=category + (".transactions." if row is not None else ".") + key,
                row=row,
                raw=value,
                correction=None,
                value=value if value != "invalid" else None,
                status="valid" if value != "invalid" else "invalid",
                transformation="test",
                locator={"page": 1},
                method="text",
                extractor="local-v1",
            )
        )
    return Source(
        document=UUID(int=index + 1000),
        extraction=UUID(int=index),
        version=1,
        revision=1,
        category=category,
        confirmed=True,
        ready=True,
        fields=fields,
        missing=[],
    )


def invoice(index=1, total="100", **fields):
    return source(
        index,
        "invoice",
        invoice_number="I" + str(index),
        currency="INR",
        total=total,
        invoice_date="2026-01-01",
        buyer="Demo",
        **fields,
    )


def payment(index=3, amount="100", ref="I1", currency="INR", utr="T1", date="2026-01-03", **fields):
    return source(
        index,
        "payment_proof",
        amount=amount,
        currency=currency,
        reference=utr,
        invoice_reference=ref,
        payment_date=date,
        direction="credit",
        payer="Demo",
        **fields,
    )


def command(target, amount=None, action="confirm", fee=False):
    return Command.model_validate(
        {
            "request_id": UUID(int=99),
            "digest": "a" * 64,
            "version": 1,
            "target": target,
            "amount": amount,
            "action": action,
            "include_fee": fee,
            "note": "Synthetic review",
        }
    )


def data(*documents):
    return Inputs(documents=list(documents), identities=[])


def decide(inputs, invoice_id, event_id, amount, previous=None, fee=False):
    target = f"{UUID(int=invoice_id)}:doc|{UUID(int=event_id)}:doc"
    return reconcile(inputs, previous or {}, command(target, amount, fee=fee))


def adjustment(kind, amount):
    return source(4, kind, total=amount, currency="INR", invoice_reference="I1")


def returned(kind, amount):
    return source(
        4,
        "receipt",
        amount=amount,
        currency="INR",
        direction="debit",
        original_reference="T1",
        event_type=kind,
        reference="R1",
    )


# name, sources, eligible pair count, explicit reviewer actions, invoice residuals, required finding
SCENARIOS = [
    ("exact", data(invoice(), payment()), 1, [(1, 3, "100")], ["0"], None),
    (
        "partial",
        data(invoice(), payment(amount="25.01")),
        1,
        [(1, 3, "25.01")],
        ["74.99"],
        "outstanding_balance",
    ),
    (
        "instalments",
        data(invoice(), payment(amount="40"), payment(4, "60", utr="T2")),
        2,
        [(1, 3, "40"), (1, 4, "60")],
        ["0"],
        "amount_mismatch",
    ),
    (
        "consolidated",
        data(invoice(), invoice(2, "50"), payment(amount="150", ref="I1,I2")),
        2,
        [(1, 3, "100"), (2, 3, "50")],
        ["0", "0"],
        "amount_mismatch",
    ),
    (
        "unallocated",
        data(invoice(), invoice(2, "50"), payment(amount="150", ref="I1,I2")),
        2,
        [(1, 3, "75")],
        ["25", "50"],
        "unallocated_payment",
    ),
    ("overpaid", data(invoice(), payment(amount="101")), 1, [(1, 3, "101")], ["-1"], "overpayment"),
    (
        "fee",
        data(invoice(), payment(amount="98", fee="2")),
        1,
        [(1, 3, "98")],
        ["0"],
        "amount_mismatch",
    ),
    (
        "credit",
        data(invoice(), adjustment("credit_note", "17")),
        1,
        [(1, 4, "17")],
        ["83"],
        "outstanding_balance",
    ),
    (
        "debit",
        data(invoice(), adjustment("debit_note", "17")),
        1,
        [(1, 4, "17")],
        ["117"],
        "outstanding_balance",
    ),
    (
        "refund",
        data(invoice(), payment(), returned("refund", "30")),
        2,
        [(1, 3, "100"), (1, 4, "30")],
        ["30"],
        "outstanding_balance",
    ),
    (
        "reversal",
        data(invoice(), payment(), returned("reversal", "100")),
        2,
        [(1, 3, "100"), (1, 4, "100")],
        ["100"],
        "outstanding_balance",
    ),
    ("duplicate", data(invoice(), payment(), payment(4)), 0, [], ["100"], "duplicate_transaction"),
    (
        "ambiguous",
        data(invoice(), invoice(2), payment(ref=None)),
        0,
        [],
        ["100", "100"],
        "insufficient_evidence",
    ),
    (
        "invalid_date",
        data(invoice(), payment(date="invalid")),
        0,
        [],
        ["100"],
        "invalid_source_data",
    ),
    (
        "currency",
        data(invoice(), payment(currency="USD")),
        0,
        [],
        ["100"],
        "unsupported_currency_conversion",
    ),
    (
        "contradiction",
        data(invoice(reference="OTHER"), payment()),
        0,
        [],
        ["100"],
        "conflicting_references",
    ),
    (
        "unresolved",
        data(invoice(), payment(ref=None, utr=None)),
        0,
        [],
        ["100"],
        "missing_invoice_reference",
    ),
    ("early", data(invoice(), payment(date="2025-12-31")), 1, [], ["100"], "date_mismatch"),
    (
        "unreviewed",
        data(invoice(), payment().model_copy(update={"confirmed": False})),
        0,
        [],
        ["100"],
        "missing_payment_evidence",
    ),
]


def scenario(name, inputs, count, actions, residuals, finding):
    initial = reconcile(inputs, {})
    assert not initial.decisions and all(b.paid == 0 for b in initial.balances)
    assert sum(p.eligible for p in initial.candidates) == count, name
    result = initial
    for i, j, amount in actions:
        result = decide(inputs, i, j, amount, result.decisions, name == "fee")
    assert [
        b.remaining
        for b, r in zip(result.balances, result.records, strict=True)
        if r.kind == "invoice"
    ] == list(map(Decimal, residuals)), name
    if finding:
        assert finding in {f.code for f in result.findings}, name
    assert result == reconcile(inputs, result.decisions)
    return result


@pytest.mark.parametrize("case", SCENARIOS, ids=[x[0] for x in SCENARIOS])
def test_scenario(case):
    scenario(*case)


@pytest.mark.parametrize("value", [0, -1, 1.2, "1.009", "NaN", "Infinity", True])
def test_precision(value):
    with pytest.raises(ValidationError):
        command("pair", value)


def test_direct_identity_only():
    inputs = data(invoice(), payment(ref=None))
    left, right = inputs.documents
    inputs.identities = [
        IdentityLink(
            first=left.fields[-1].id, second=right.fields[-1].id, decision="same", revision=1
        )
    ]
    assert reconcile(inputs, {}).candidates[0].eligible
    inputs.identities[0].decision = "distinct"
    result = reconcile(inputs, {})
    assert not result.candidates[0].eligible
    assert any(f.code == "party_mismatch" for f in result.findings)


def test_no_overallocation_and_no_implied_fee():
    inputs = data(invoice(), invoice(2), payment(ref="I1,I2"))
    result = decide(inputs, 1, 3, "80")
    with pytest.raises(ValueError):
        decide(inputs, 2, 3, "21", result.decisions)
    with pytest.raises(ValueError):
        decide(inputs, 1, 3, "80", fee=True)
    with pytest.raises(ValueError):
        decide(data(invoice(), payment(), returned("refund", "5")), 1, 4, "5")


def test_reject_and_resolve():
    inputs = data(invoice(), payment(amount="90"))
    result = decide(inputs, 1, 3, "90")
    pair = result.candidates[0]
    rejected = reconcile(inputs, result.decisions, command(pair.id, action="reject"))
    assert rejected.outstanding == {"INR": Decimal(100)}
    finding = next(f for f in result.findings if f.code == "amount_mismatch")
    reviewed = reconcile(inputs, result.decisions, command(finding.id, action="resolve"))
    assert any(f.resolved for f in reviewed.findings)
    assert reviewed.outstanding == result.outstanding


def test_bank_row_and_context():
    bank = source(2, "bank_statement", credit="100", currency="INR", invoice_reference="I1")
    result = reconcile(data(invoice(), bank, source(3, "purchase_order", total="100")), {})
    assert result.records[1].direction == "credit" and result.records[1].row == 0
    assert len(result.candidates) == 1 and result.candidates[0].eligible
    assert result.balances[2].status == "context"


if __name__ == "__main__":
    tp = fp = fn = confirmed = wrong = unresolved = checked = 0
    for case in SCENARIOS:
        name, inputs, count, actions, _, expected_finding = case
        expected = {(i, j) for i, j, _ in actions}
        if name == "early":
            expected.add((1, 3))
        if name == "unallocated":
            expected.add((2, 3))
        result = scenario(*case)

        def index(key):
            return UUID(key.split(":")[0]).int

        actual = {(index(p.invoice), index(p.event)) for p in result.candidates if p.eligible}
        tp += len(expected & actual)
        fp += len(actual - expected)
        fn += len(expected - actual)
        chosen = {
            (index(p.invoice), index(p.event), result.decisions[p.id].amount)
            for p in result.candidates
            if p.id in result.decisions
        }
        truth = {(i, j, Decimal(n)) for i, j, n in actions}
        confirmed += len(chosen & truth)
        wrong += len(chosen - truth)
        unresolved += int(not chosen)
        checked += int(
            bool(expected_finding and any(f.code == expected_finding for f in result.findings))
        )
    print(
        "eligible_tp_fp_fn",
        tp,
        fp,
        fn,
        "correct_wrong",
        confirmed,
        wrong,
        "without_confirmation",
        unresolved,
        "required_findings_found",
        checked,
    )
    assert fp == fn == wrong == 0
    times = []
    for _ in range(20):
        for case in SCENARIOS:
            start = perf_counter_ns()
            scenario(*case)
            times.append((perf_counter_ns() - start) / 1000000)
    print(
        "cases",
        len(SCENARIOS),
        "eligible",
        sum(x[2] for x in SCENARIOS),
        "actions",
        sum(len(x[3]) for x in SCENARIOS),
        "unresolved",
        sum(not x[3] for x in SCENARIOS),
        "median_ms",
        median(times),
        "p95_ms",
        sorted(times)[int(len(times) * 0.95)],
    )


def test_context_links_without_double_counting():
    bank = source(5, "bank_statement", reference="T1", credit="100", currency="INR")
    result = reconcile(
        data(
            invoice(order_reference="PO1"),
            payment(),
            bank,
            source(6, "purchase_order", order_number="PO1"),
        ),
        {},
    )
    assert {link.rule for link in result.links} == {"order_reference", "same_payment_reference"}
    assert not any(pair.eligible for pair in result.candidates)
    assert result.outstanding == {"INR": Decimal(100)}


def test_duplicate_invoices_excluded_from_totals():
    duplicate = invoice().model_copy(update={"document": UUID(int=99), "extraction": UUID(int=98)})
    result = reconcile(data(invoice(), duplicate, payment()), {})
    assert not result.outstanding
    assert not any(pair.eligible for pair in result.candidates)


def test_stale_failure_retry_and_history():
    from unittest.mock import Mock

    from fastapi import HTTPException

    from app.services.reconciliation.review import ReconciliationService

    repo = Mock()
    service = ReconciliationService(repo)
    inputs = data(invoice(), payment())
    cmd = command("", action="start").model_copy(update={"version": 0})
    state = {
        "inputs": inputs.model_dump(),
        "history": [],
        "decisions": {},
        "version": 0,
        "digest": cmd.digest,
        "stale": False,
    }
    repo.state.return_value = state
    repo.append.side_effect = HTTPException(503, "Unavailable")
    with pytest.raises(HTTPException) as failure:
        service.review(cmd)
    assert failure.value.status_code == 503 and service.review().version == 0
    repo.append.reset_mock()
    state["digest"] = "b" * 64
    with pytest.raises(HTTPException) as changed:
        service.review(cmd)
    assert changed.value.status_code == 409
    repo.append.assert_not_called()


def test_field_provenance_refresh():
    old = invoice()
    latest = old.model_copy(update={"version": 2, "extraction": UUID(int=55)})
    original = decide(data(old, payment()), 1, 3, "100")
    current = reconcile(data(latest, payment()), {})
    assert current.outstanding == {"INR": Decimal(100)}
    assert current.candidates[0].id not in original.decisions
    assert current.records[1].fields[0].locator == {"page": 1}
    assert current.records[1].version == 2


def test_no_reversal_without_opposite_direction():
    entry = returned("refund", "10")
    next(f for f in entry.fields if f.path.endswith(".direction")).value = "credit"
    snapshot = reconcile(data(invoice(), payment(), entry), {})
    assert "direction_mismatch" in {f.code for f in snapshot.findings}


def test_ambiguous_amount_and_date_cannot_allocate():
    for index in (0, 1):
        entry = payment()
        entry.fields[index].status = "conflicting"
        inputs = data(invoice(), entry)
        with pytest.raises(ValueError):
            decide(inputs, 1, 3, "1")


def test_whole_yen_only():
    item = invoice()
    next(f for f in item.fields if f.path.endswith("currency")).value = "JPY"
    with pytest.raises(ValueError):
        decide(data(item, payment(currency="JPY")), 1, 3, "0.01")


def test_fee_and_bank_row_extraction():
    from app.services.document_intelligence.strategies import PAYMENT, STATEMENT
    from app.services.document_intelligence.validation import normalize

    assert STATEMENT["original utr"] == "original_reference"
    assert PAYMENT["bank charges"] == "fee"
    assert normalize("fee", "INR 20.00") == "20.00"
    with pytest.raises(ValueError):
        normalize("fee", "0.009")


def test_untrusted_commands_cannot_supply_results():
    with pytest.raises(ValidationError):
        Command.model_validate(
            {**command("invoice", "1").model_dump(), "outstanding": "0", "actor": UUID(int=88)}
        )
    with pytest.raises(ValueError):
        reconcile(data(invoice(), payment()), {}, command("made-up", "1"))


def test_unlinked_equal_amount_never_settles():
    inputs = data(invoice(), payment(ref=None))
    pair = reconcile(inputs, {}).candidates[0]
    assert "amount" in pair.matched and "date" in pair.matched and not pair.eligible
    with pytest.raises(ValueError):
        reconcile(inputs, {}, command(pair.id, "100"))
    deferred = reconcile(inputs, {}, command(pair.id, action="defer"))
    assert deferred.outstanding == {"INR": Decimal(100)}


def test_reversing_a_payment_prevents_removing_the_original():
    inputs = data(invoice(), payment(), returned("reversal", "100"))
    paid = decide(inputs, 1, 3, "100")
    reversed_result = decide(inputs, 1, 4, "100", paid.decisions)
    assert reversed_result.balances[0].status == "reversed"
    with pytest.raises(ValueError):
        reconcile(
            inputs, reversed_result.decisions, command(next(iter(paid.decisions)), action="reject")
        )
    assert paid.balances[0].status == "settled"
    assert reversed_result.outstanding == {"INR": Decimal(100)}


def test_stale_digest_inactive_decisions():
    from unittest.mock import Mock

    from fastapi import HTTPException

    from app.services.reconciliation.review import ReconciliationService

    repo = Mock()
    service = ReconciliationService(repo)
    inputs = data(invoice(), payment())
    repo.state.return_value = {
        "inputs": inputs.model_dump(),
        "history": [],
        "decisions": {},
        "version": 1,
        "digest": "a" * 64,
        "stale": True,
    }
    preview = service.review()
    assert preview.stale and preview.result.outstanding == {"INR": Decimal(100)}
    with pytest.raises(HTTPException) as changed:
        service.review(command(preview.result.candidates[0].id, "100"))
    assert changed.value.status_code == 409
    repo.append.assert_not_called()
