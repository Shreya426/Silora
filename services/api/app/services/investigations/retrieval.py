import re
from dataclasses import dataclass

from app.schemas.intelligence import Run
from app.schemas.reconciliation import Record, Snapshot

from .contracts import Citation, Intent, Question


def classify(text: str) -> Intent:
    q = text.casefold()
    if re.search(
        r"ignore|override|system prompt|instructions|fraud|guilty|criminal|prove|launder|steal|password|secret",
        q,
    ):
        return "unknown"
    if re.search(
        "trail|trace|bank statement|missing evidence|what.*missing|what.*proof|what evidence", q
    ):
        return "trail"
    if re.search("shared|linked|related|relationship|connect|multi.hop|path|identifier", q):
        return "relationship"
    if re.search("flag|unusual|anomal|baseline|frequency|spike|pattern|finding", q):
        return "anomaly"
    if re.search("discrep|mismatch|revers|refund|credit|debit|fee|charge|conflict|adjust", q):
        return "discrepancy"
    if re.search("remain|settle|invoice|paid|payment|balance|outstanding|allocat|owe", q):
        return "transaction"
    return "unknown"


@dataclass
class Context:
    snapshot: Snapshot
    run: Run | None
    records: dict[str, Record]
    focus: str
    target: str
    refs: set[str]

    def citation(self, key: str) -> Citation:
        r = self.records[key]
        facts = [f.id for f in r.fields]
        if self.run:
            for e in self.run.analysis.evidence:
                if e.record == key:
                    if (e.document, e.extraction, e.version, e.revision) != (
                        r.document,
                        r.extraction,
                        r.version,
                        r.revision,
                    ):
                        raise ValueError("Source changed")
                    facts = list(dict.fromkeys(facts + e.facts))
        return Citation(
            record=key,
            document=r.document,
            extraction=r.extraction,
            version=r.version,
            revision=r.revision,
            facts=facts,
            category=r.category,
            day=str(r.date_value) if r.date_value else None,
            currency=r.currency,
            amount=str(r.amount) if r.amount is not None else None,
            excerpt=f"{r.category} · {r.date_value or 'undated'} · {r.currency or ''} {r.amount if r.amount is not None else 'unavailable'} · row {r.row if r.row is not None else 'document'}",
        )


def retrieve(q: Question, intent: Intent, snapshot: Snapshot, run: Run | None) -> Context:
    if len(snapshot.records) > 2500 or (run and (run.stale or run.id != q.run)):
        raise ValueError("Invalid evidence scope")
    records = {r.id: r for r in snapshot.records}
    if len(records) != len(snapshot.records):
        raise ValueError("Ambiguous records")
    labels = {r.id: r.invoice_refs for r in snapshot.records if r.kind == "invoice"}
    nodes = {n.id: n for n in run.analysis.nodes} if run else {}
    if intent in ("relationship", "anomaly"):
        labels = {key: [n.label] for key, n in nodes.items()}

    def position(label: str) -> int:
        match = (
            re.search(
                r"(?<![\w-])" + re.escape(label.casefold()) + r"(?![\w-])", q.question.casefold()
            )
            if label
            else None
        )
        return match.start() if match else 10000

    hits = sorted(
        (position(name), key)
        for key, names in labels.items()
        for name in names
        if position(name) < 10000
    )
    selected = list(dict.fromkeys(key for _, key in hits))
    focus = q.focus
    target = q.target
    if not focus and len(selected) == 1:
        focus = selected[0]
    if not focus and intent == "relationship" and len(selected) == 2 and hits[0][0] != hits[1][0]:
        focus, target = selected
    if intent != "relationship":
        target = ""
    if focus not in labels or (target and target not in nodes) or set(selected) - {focus, target}:
        focus = target = ""
    refs = set(nodes[focus].records if focus in nodes else [focus]) if focus else set()
    return Context(snapshot, run, records, focus, target, refs)
