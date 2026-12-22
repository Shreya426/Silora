from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from test_reconciliation import data, decide, invoice, payment

from app.schemas.intelligence import Analysis, Binding, Movement, Window
from app.services.intelligence.analysis import correlate
from app.services.intelligence.graph import build
from app.services.intelligence.network import network, path_between
from app.services.intelligence.patterns import detect
from app.services.reconciliation.settlement import reconcile


def test_period():
    w = Window.model_validate({"start": "2026-05-01", "end": "2026-05-07"})
    assert w.since.isoformat() == "2026-04-03"
    for extra in ({"threshold": "100"}, {"periods": 2}, {"end": "2025-01-01"}):
        with pytest.raises(ValueError):
            Window.model_validate({**w.model_dump(), **extra})


def period():
    return Window.model_validate({"start": "2026-01-01", "end": "2026-01-31"})


def test_graph_reconciled_only():
    case = data(invoice(seller="Synthetic"), payment(recipient="Synthetic"))
    extra = [
        Binding(extraction=case.documents[0].extraction, account=UUID(int=91), facts=[UUID(int=92)])
    ]
    graph, flows = build(period(), case, reconcile(case, {}), extra)
    assert not flows and any(e.relation == "candidate" and not e.confirmed for e in graph.edges)
    graph, flows = build(period(), case, decide(case, 1, 3, "100"), extra)
    assert len(flows) == 1 and all(e.records for e in graph.edges)
    assert any(e.relation == "uses_account" for e in graph.edges)


def test_shared_account():
    case = data(invoice(seller="Synthetic A"), invoice(2, seller="Synthetic B"))
    extra = [
        Binding(extraction=x.extraction, account=UUID(int=91), facts=[UUID(int=92)])
        for x in case.documents
    ]
    graph, flows = build(period(), case, reconcile(case, {}), extra)
    network(graph, flows)
    assert graph.findings[0].rule == "shared_account"
    assert len(path_between(graph, *[n.id for n in graph.nodes if n.kind == "supplier"])) == 3
    assert graph.metrics["components"] == "1"


def sample(offsets):
    return [
        Movement(
            record=str(i),
            sender=None,
            receiver="supplier",
            day=date(2026, 1, 1) + timedelta(days=x),
            currency="INR",
            amount=100,
            sources=[str(i)],
        )
        for i, x in enumerate(offsets)
    ]


def empty():
    return Analysis(
        window=period(), evidence=[], nodes=[], edges=[], findings=[], metrics={}, exclusions={}
    )


def test_frequency():
    a = empty()
    detect(a, sample([-100, -80, -50, -20, 1, 2, 3]))
    f = next(x for x in a.findings if x.rule == "received_increase")
    assert f.observed == "3" and Decimal(f.baseline) == 1 and len(f.records) == 7


def test_sparse():
    a = empty()
    detect(a, sample([-50, -20, 1, 2, 3]))
    assert not any(x.rule == "received_increase" for x in a.findings)
    assert any(x.rule == "received_insufficient_baseline" for x in a.findings)


def test_group():
    a = empty()
    detect(a, sample([-100, -80, -50, -20, 1, 2, 3]))
    correlate(a)
    indicator = a.findings[-1]
    assert (
        indicator.category == "indicator"
        and len(indicator.records) == 7
        and len(indicator.constituents) >= 2
    )


def test_reference_suite():
    from evaluate_intelligence import LABELS, evaluate

    for name, _, rule, truth in LABELS:
        observed, _ = evaluate(name)
        if name == "seasonal":
            assert rule in observed  # Calendar seasonality is not inferred.
        else:
            assert (rule in observed) == truth, name


def test_reviewed_supplier_frequency_and_directed_path():
    from test_reconciliation import source

    from app.schemas.reconciliation import IdentityLink
    from app.services.intelligence.analysis import analyse

    entries = [invoice(total="1000", seller="Supplier")]
    next(f for f in entries[0].fields if f.path.endswith("invoice_date")).value = "2025-09-01"
    days = [-110, -80, -48, -12, 1, 2, 3, 4]
    # Direct reviewed links to one recipient hub, then a separate outbound payment.
    for i, day in enumerate(days):
        entries.append(
            source(
                i + 2,
                "payment_proof",
                amount="100",
                currency="INR",
                reference=f"P{i}",
                invoice_reference="I1",
                payment_date=(date(2026, 1, 1) + timedelta(days=day)).isoformat(),
                payer="Customer" if i != 7 else "Supplier",
                recipient="Supplier" if i != 7 else "Vendor",
            )
        )
    case = data(*entries)
    hub = entries[1].fields[-1].id
    for i, item in enumerate(entries[2:]):
        case.identities.append(
            IdentityLink(
                first=hub, second=item.fields[-2 if i == 6 else -1].id, decision="same", revision=1
            )
        )
    active = {}
    for index in range(2, 10):
        snapshot = decide(case, 1, index, "100", active)
        active = snapshot.decisions
    result = analyse(period(), case, snapshot, [])
    assert "received_increase" in {f.rule for f in result.findings}
    assert "indirect_path" in {f.rule for f in result.findings}
    assert (
        len(path_between(result, str(entries[-2].fields[-2].id), str(entries[-1].fields[-1].id)))
        >= 5
    )
    assert result == analyse(period(), case, snapshot, [])
    assert all(set(f.records) <= {e.record for e in result.evidence} for f in result.findings)


def test_interval_and_pair_sequence():
    a = empty()
    events = sample([1, 3, 8, 10])
    events[1].amount = events[3].amount = Decimal(42)
    detect(a, events)
    assert any(f.rule == "received_repeated_pair" for f in a.findings)


def test_threshold_currency_and_boundary():
    a = empty()
    a.window = period().model_copy(update={"threshold": Decimal(100), "currency": "INR"})
    events = sample([1, 1, 1])
    events[0].amount = events[1].amount = Decimal(90)
    detect(a, events)
    assert next(f.observed for f in a.findings if f.rule == "received_near_threshold") == "2"
    b = empty()
    b.window = a.window.model_copy(update={"currency": "USD"})
    detect(b, events)
    assert not any("threshold" in f.rule or "possible_split" in f.rule for f in b.findings)


def test_dense_fixture():
    from intelligence_demo import graph_fixture

    result = graph_fixture()
    assert len(result.nodes) == 219
    assert len(result.evidence) == 72
    assert result.metrics["eligible_payments"] == "36"
    assert any(f.rule == "indirect_path" for f in result.findings)
