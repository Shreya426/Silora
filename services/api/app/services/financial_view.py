"""Read-only case projection. Keep money, decisions and source identity on the server."""

from collections import Counter, defaultdict
from decimal import Decimal

from fastapi import HTTPException

from app.schemas.reconciliation import Contract, Review


class Invoice(Contract):
    id: str
    buyer: str
    gross: str
    paid: str
    returned: str
    fees: str
    adjustments: str
    remaining: str
    action: str
    status: str
    record: str


class Entry(Contract):
    id: str
    invoice: str
    buyer: str
    day: str
    kind: str
    amount: str
    status: str
    document: str
    version: int
    record: str
    locator: str
    basis: str


class FinancialView(Contract):
    issuer: str
    cases: list[Invoice]
    rows: list[Entry]
    totals: dict[str, str]
    excluded: int
    version: int
    digest: str


def project(review: Review, issuer: str, buyer: str) -> FinancialView:
    if review.stale or not review.version:
        raise HTTPException(409, "Current reconciliation required")
    snapshot = review.result
    records = {r.id: r for r in snapshot.records}
    balances = {b.record: b for b in snapshot.balances}
    references = Counter(
        ref
        for item in records.values()
        if item.kind == "invoice"
        for ref in set(item.invoice_refs or [item.reference or item.id])
    )
    by_invoice = defaultdict(list)
    for candidate in snapshot.candidates:
        by_invoice[candidate.invoice].append(candidate)
    invoices = []
    entries = []
    included = set()
    for r in records.values():
        b = balances[r.id]
        if r.kind != "invoice" or r.currency != "INR" or b.remaining is None or r.amount is None:
            continue
        ref = (r.invoice_refs or [r.reference or r.id])[0]
        if references[ref] > 1:
            ref = r.id
        related = by_invoice[r.id]
        pending = any(
            p.id not in snapshot.decisions or snapshot.decisions[p.id].action == "defer"
            for p in related
        )
        action = (
            "Review unconfirmed comparisons against the original records."
            if pending
            else "Review the balance and payment evidence."
            if b.remaining
            else "Retain the allocation references."
        )
        invoices.append(
            Invoice(
                id=ref,
                buyer=buyer,
                gross=str(r.amount),
                paid=str(b.paid),
                returned=str(b.returned),
                fees=str(b.fees),
                adjustments=str(b.adjustments),
                remaining=str(b.remaining),
                status=b.status,
                record=r.id,
                action=action,
            )
        )
        for pair in [None, *related]:
            item = records[pair.event] if pair else r
            if item.currency != "INR" or item.amount is None:
                continue
            decision = snapshot.decisions.get(pair.id) if pair else None
            state = {"confirm": "Confirmed", "reject": "Rejected", "defer": "Deferred"}.get(
                decision.action if decision else "", "Suggested" if pair else "Issued"
            )
            amount = decision.amount if decision and decision.action == "confirm" else item.amount
            basis = (
                (
                    "Matched: "
                    + ", ".join(pair.matched)
                    + " · Missing: "
                    + ", ".join(pair.missing)
                    + " · Conflicts: "
                    + ", ".join(pair.conflicts)
                )
                if pair
                else "Invoice record"
            )
            entries.append(
                Entry(
                    id=pair.id if pair else ref,
                    invoice=ref,
                    buyer=buyer,
                    day=str(item.date_value or "Undated"),
                    kind=item.kind,
                    amount=str(amount),
                    status=state,
                    document=str(item.document),
                    version=item.version,
                    record=str(item.id),
                    locator=f"{item.reference or item.category} · v{item.version} · revision {item.revision}"
                    + (f" · row {item.row}" if item.row is not None else ""),
                    basis=basis,
                )
            )
            included.add(item.id)
    totals = {
        key: str(sum((Decimal(getattr(i, key)) for i in invoices), Decimal(0)))
        for key in ("gross", "paid", "returned", "adjustments", "fees")
    }
    totals["remaining"] = str(snapshot.outstanding.get("INR", 0))
    return FinancialView(
        issuer=issuer,
        cases=invoices,
        rows=sorted(entries, key=lambda e: e.day),
        totals=totals,
        excluded=len(records) - len(included),
        version=review.version,
        digest=review.digest,
    )
