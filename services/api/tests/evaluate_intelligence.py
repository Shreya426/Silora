"""Independent focal labels. Only the predeclared rule is scored on each fixture."""

import tracemalloc
from collections import defaultdict
from decimal import Decimal
from statistics import median
from time import perf_counter_ns
from uuid import UUID

from test_intelligence import empty, period, sample
from test_reconciliation import data, decide, invoice, payment, returned

from app.schemas.intelligence import Binding
from app.schemas.reconciliation import IdentityLink
from app.services.intelligence.analysis import correlate
from app.services.intelligence.graph import build
from app.services.intelligence.network import network
from app.services.intelligence.patterns import detect
from app.services.reconciliation.settlement import reconcile

LABELS = [
    ("normal", "amount", "received_upper_tail", False),
    ("large", "amount", "received_upper_tail", True),
    ("increase", "frequency", "received_increase", True),
    ("same", "sequence", "received_equal_amount", True),
    ("split", "sequence", "received_possible_split", True),
    ("new_supplier", "counterparty", "paid_new_party", True),
    ("shared_account", "relationship", "shared_account", True),
    ("shared_identifier", "relationship", "shared_identifier", True),
    ("concentration", "counterparty", "paid_concentration", True),
    ("interval", "temporal", "received_interval_change", True),
    ("dormant", "temporal", "received_reactivation", True),
    ("chain", "network", "indirect_path", True),
    ("reciprocal", "network", "reciprocal_payments", True),
    ("seasonal", "frequency", "received_increase", False),
    ("sparse", "coverage", "received_insufficient_baseline", True),
    ("distinct", "relationship", "shared_account", False),
    ("duplicate", "eligibility", "included", False),
    ("reversed", "eligibility", "included", False),
    ("unreconciled", "eligibility", "included", False),
    ("currencies", "frequency", "received_increase", False),
    ("normal_gap", "temporal", "received_interval_change", False),
    ("normal_supplier", "counterparty", "paid_new_party", False),
    ("no_split", "sequence", "received_possible_split", False),
    ("disconnected", "network", "indirect_path", False),
    ("sufficient", "coverage", "received_insufficient_baseline", False),
    ("paid", "eligibility", "included", True),
]


def evaluate(name):
    a = empty()
    if name in {"paid", "duplicate", "reversed", "unreconciled"}:
        case = data(invoice(), payment())
        if name == "duplicate":
            case.documents.append(payment(4))
        if name == "reversed":
            case.documents.append(returned("reversal", "100"))
        snapshot = reconcile(case, {})
        if name in {"paid", "reversed"}:
            snapshot = decide(case, 1, 3, "100")
        if name == "reversed":
            snapshot = decide(case, 1, 4, "100", snapshot.decisions)
        a, events = build(period(), case, snapshot, [])
    elif name in {"shared_account", "shared_identifier", "distinct"}:
        case = data(invoice(seller="A"), invoice(2, seller="B"))
        extras = []
        for i, doc in enumerate(case.documents):
            extras.append(
                Binding(
                    extraction=doc.extraction,
                    account=UUID(int=50 + (i if name == "distinct" else 0))
                    if name != "shared_identifier"
                    else None,
                    identifier=UUID(int=91) if name == "shared_identifier" else None,
                    facts=[UUID(int=80 + i)],
                )
            )
        if name == "distinct":
            case.identities.append(
                IdentityLink(
                    first=case.documents[0].fields[-1].id,
                    second=case.documents[1].fields[-1].id,
                    decision="distinct",
                    revision=1,
                )
            )
        a, events = build(period(), case, reconcile(case, {}), extras)
    else:
        offsets = [-115, -98, -89, -72, -55, -39, -25, -9]
        current = [2, 14]
        if name in {"increase", "seasonal", "currencies"}:
            current = [1, 4, 8, 15, 19, 24]
        if name in {"same", "interval", "concentration"}:
            current = [2, 3, 4]
        if name == "dormant":
            offsets = [-111, -93, -78]
        if name == "sparse":
            offsets = [-10]
        if name in {"split", "no_split"}:
            current = [3, 3]
            a.window = period().model_copy(
                update={
                    "threshold": Decimal("150" if name == "split" else "300"),
                    "currency": "INR",
                }
            )
        events = sample(offsets + current)
        if name == "large":
            events[-1].amount *= 12
        if name == "currencies":
            for f in events[-3:]:
                f.currency = "USD"
        if name in {"concentration", "new_supplier", "normal_supplier"}:
            for i, f in enumerate(events):
                f.sender = "payer"
                f.receiver = "A" if i % 2 else "B"
            if name == "concentration":
                for f in events[-3:]:
                    f.receiver = "A"
            if name == "new_supplier":
                events[-1].receiver = "C"
        if name in {"chain", "reciprocal", "disconnected"}:
            events = sample([1, 5])
            events[0].sender, events[0].receiver = "A", "B"
            events[1].sender = "X" if name == "disconnected" else "B"
            events[1].receiver = "A" if name == "reciprocal" else "C"
    network(a, events)
    detect(a, events)
    correlate(a)
    known = {item.record for item in a.evidence} | {r for f in events for r in f.sources}
    assert all(f.explanation and f.observed and f.baseline and f.version for f in a.findings)
    assert all(f.records and set(f.records) <= known for f in a.findings)
    return {f.rule for f in a.findings} | ({"included"} if events else set()), len(a.findings)


def benchmark():
    scores = defaultdict(lambda: [0, 0, 0, 0])
    elapsed = []
    timings = defaultdict(list)
    peaks = defaultdict(int)
    total = 0
    for name, category, rule, truth in LABELS:
        for _ in range(10):
            start = perf_counter_ns()
            rules, count = evaluate(name)
            elapsed.append((perf_counter_ns() - start) / 1e6)
            timings[category].append(elapsed[-1])
        total += count
        positive = rule in rules
        scores[category][0 if truth and positive else 1 if positive else 2 if truth else 3] += 1
        if positive != truth:
            print("mismatch", name)
    for name, category, *_ in LABELS:
        tracemalloc.start()
        evaluate(name)
        peaks[category] = max(peaks[category], tracemalloc.get_traced_memory()[1])
        tracemalloc.stop()
    for category, durations in timings.items():
        print(
            category,
            round(median(durations), 3),
            round(sorted(durations)[int(len(durations) * 0.95)], 3),
            peaks[category],
        )
    peak = max(peaks.values())
    print(
        dict(scores),
        "findings",
        total,
        "median",
        median(elapsed),
        "p95",
        sorted(elapsed)[int(0.95 * len(elapsed))],
        "peak_bytes",
        peak,
    )


if __name__ == "__main__":
    benchmark()
