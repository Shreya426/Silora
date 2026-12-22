"""Replay the active decisions from zero. No floating point or implied fees."""

from collections import Counter, defaultdict
from decimal import Decimal

from app.schemas.reconciliation import (
    Balance,
    Candidate,
    Command,
    Finding,
    Inputs,
    Record,
    Snapshot,
)

from . import ReviewError
from .ingestion import ingest
from .matching import candidates, finding


def allocate(
    records: dict[str, Record], pairs: list[Candidate], decisions: dict[str, Command]
) -> dict[str, Balance]:
    ledger = {
        key: Balance(record=key, status="unmatched", remaining=r.amount)
        for key, r in records.items()
    }
    returned: dict[str, Decimal] = defaultdict(Decimal)
    applied: dict[str, Decimal] = defaultdict(Decimal)
    for pair in pairs:
        decision = decisions.get(pair.id)
        if not decision or decision.action != "confirm":
            continue
        invoice, event = ledger[pair.invoice], ledger[pair.event]
        source = records[pair.event]
        amount = decision.amount
        if (
            not pair.eligible
            or amount is None
            or event.remaining is None
            or amount > event.remaining
        ):
            raise ReviewError("Check eligibility and remaining event amount.")
        if source.currency == "JPY" and amount != amount.to_integral_value():
            raise ReviewError("JPY allocations require whole units.")
        event.remaining -= amount
        if decision.include_fee:
            if source.kind != "payment" or not source.fee or event.fees:
                raise ReviewError("A documented fee can be applied only once per payment.")
            invoice.fees += source.fee
            event.fees = source.fee
        if source.kind == "payment":
            invoice.paid += amount
            applied[pair.id] = amount
        elif source.kind in {"credit_note", "debit_note"}:
            invoice.adjustments += amount if source.kind == "debit_note" else -amount
        elif pair.original:
            returned[pair.invoice + "|" + pair.original] += amount
            invoice.returned += amount
            ledger[pair.original].returned += amount
        else:
            raise ReviewError("Original payment required.")
    for key, value in returned.items():
        if value > applied[key]:
            raise ReviewError("Return exceeds confirmed payment on this invoice.")
    for key, balance in ledger.items():
        record = records[key]
        if record.kind == "support":
            balance.status = "context"
            balance.remaining = None
        elif record.issues or balance.remaining is None:
            balance.status = "requires_review"
            balance.remaining = None
        elif record.kind == "invoice":
            balance.remaining += balance.adjustments
            if balance.remaining < 0:
                raise ReviewError("Credit exceeds the adjusted invoice.")
            net = balance.paid - balance.returned + balance.fees
            balance.remaining -= net
            if balance.remaining < 0:
                balance.status = "overpaid"
            elif not balance.remaining:
                balance.status = "settled"
            elif net:
                balance.status = "partially_settled"
            elif balance.returned:
                balance.status = "reversed"
            elif balance.adjustments:
                balance.status = "adjusted"
        elif balance.returned == record.amount:
            balance.status = "reversed"
        elif balance.remaining == 0:
            balance.status = "allocated"
        elif balance.remaining != record.amount:
            balance.status = "partially_allocated"
    return ledger


def explain(
    records: dict[str, Record],
    pairs: list[Candidate],
    ledger: dict[str, Balance],
    findings: list[Finding],
    decisions: dict[str, Command],
) -> None:
    codes = {
        "currency": "unsupported_currency_conversion",
        "return_currency": "unsupported_currency_conversion",
        "buyer": "party_mismatch",
        "seller": "party_mismatch",
        "transaction_reference": "conflicting_references",
        "invoice_reference": "conflicting_references",
        "opposite_direction": "direction_mismatch",
        "return_chronology": "date_mismatch",
        "original_payment": "missing_payment_evidence",
    }
    for pair in pairs:
        refs = [pair.invoice, pair.event]
        for code in sorted({codes[key] for key in pair.conflicts if key in codes}):
            findings.append(finding(code, refs, "conflict"))
        if "date" in pair.differences:
            findings.append(finding("date_mismatch", refs))
        if "amount" in pair.differences and "currency" in pair.matched:
            findings.append(finding("amount_mismatch", refs, "arithmetic"))
        if not pair.eligible and not pair.conflicts:
            findings.append(finding("insufficient_evidence", refs))
    for key, r in records.items():
        b = ledger[key]
        if any(issue != "duplicate_candidate" for issue in r.issues):
            findings.append(finding("invalid_source_data", [key]))
        if r.kind in {"invoice", "payment", "credit_note", "debit_note"} and not r.invoice_refs:
            findings.append(finding("missing_invoice_reference", [key]))
        if b.remaining:
            if r.kind == "invoice":
                findings.append(
                    finding(
                        "outstanding_balance" if b.remaining > 0 else "overpayment",
                        [key],
                        "arithmetic",
                    )
                )
                if not b.paid:
                    findings.append(finding("missing_payment_evidence", [key]))
            else:
                findings.append(
                    finding(
                        "unallocated_payment" if r.kind == "payment" else "unallocated_adjustment",
                        [key],
                    )
                )
    for item in findings:
        decision = decisions.get(item.id)
        item.resolved = bool(decision and decision.action == "resolve")


def reconcile(
    inputs: Inputs, previous: dict[str, Command], command: Command | None = None
) -> Snapshot:
    rows = ingest(inputs)
    records = {r.id: r for r in rows}
    pairs, findings, context = candidates(rows, inputs.identities)
    decisions = previous.copy()
    if command:
        if command.action != "confirm" and (command.amount is not None or command.include_fee):
            raise ReviewError("Only confirmations can allocate money.")
        if command.action == "start":
            if command.target:
                raise ReviewError("A fresh version cannot target a pair.")
            decisions = {}
        elif command.action in {"resolve", "reopen"}:
            if not command.note.strip():
                raise ReviewError("Explain the finding decision.")
        elif not any(p.id == command.target for p in pairs):
            raise ReviewError("Unknown comparison.")
        if command.action != "start":
            decisions[command.target] = command
    ledger = allocate(records, pairs, decisions)
    explain(records, pairs, ledger, findings, decisions)
    if (
        command
        and command.action in {"resolve", "reopen"}
        and not any(
            f.id == command.target
            and f.code
            in {
                "date_mismatch",
                "amount_mismatch",
                "missing_invoice_reference",
                "insufficient_evidence",
            }
            for f in findings
        )
    ):
        raise ReviewError("This finding requires changed evidence or allocations.")
    totals: dict[str, Decimal] = defaultdict(Decimal)
    counts: Counter[str] = Counter()
    for record in rows:
        b = ledger[record.id]
        if b.status == "context":
            continue
        counts["records"] += 1
        counts[b.status] += 1
        if record.kind == "invoice" and record.currency and b.remaining and b.remaining > 0:
            totals[record.currency] += b.remaining
    counts["review"] = len({key for f in findings if not f.resolved for key in f.records})
    return Snapshot(
        records=rows,
        links=context,
        candidates=pairs,
        balances=list(ledger.values()),
        findings=findings,
        decisions=decisions,
        outstanding=dict(totals),
        counts=dict(counts),
    )
