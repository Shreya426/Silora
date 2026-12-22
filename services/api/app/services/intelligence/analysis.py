from collections import defaultdict

from app.schemas.intelligence import Analysis, Binding, Finding, Window
from app.schemas.reconciliation import Inputs, Snapshot

from .graph import build
from .network import emit, network
from .patterns import detect


def correlate(a: Analysis) -> None:
    groups: dict[tuple[str, str | None], list[Finding]] = defaultdict(list)
    for f in a.findings:
        if f.category != "coverage":
            groups[f.subject, f.currency].append(f)
    for (subject, currency), group in groups.items():
        categories = {f.category for f in group}
        if len(categories) >= 2:
            emit(
                a,
                "indicator",
                "same_subject_window",
                subject,
                str(len(group)),
                "two or more categories",
                "Independent rules on one subject and currency. Evidence is listed once per record.",
                [r for f in group for r in f.records],
                currency,
                [f.id for f in group],
            )


def analyse(
    window: Window, inputs: Inputs, snapshot: Snapshot, bindings: list[Binding]
) -> Analysis:
    result, flows = build(window, inputs, snapshot, bindings)
    network(result, flows)
    detect(result, flows)
    correlate(result)
    result.metrics["historical_start"] = window.since.isoformat()
    result.metrics["current_payments"] = str(sum(f.day >= window.start for f in flows))
    result.metrics["historical_payments"] = str(sum(f.day < window.start for f in flows))
    result.metrics["eligible_payments"] = str(len(flows))
    return result
