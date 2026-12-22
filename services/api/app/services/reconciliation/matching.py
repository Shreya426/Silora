"""Exact evidence before corroborative rules. Never infer a party from a name."""

from itertools import combinations

from app.schemas.reconciliation import Candidate, EvidenceLink, Finding, IdentityLink, Record

from . import ReviewError


def finding(code: str, records: list[str], kind: str = "evidence") -> Finding:
    return Finding.model_validate(
        {"id": code + "|" + "|".join(records), "records": records, "kind": kind, "code": code}
    )


def party(record: Record, name: str) -> str | None:
    return next(
        (str(f.id) for f in record.fields if f.path.endswith("." + name) and f.status == "valid"),
        None,
    )


def compare(
    invoice: Record, event: Record, links: dict[frozenset[str | None], str], original: Record | None
) -> Candidate:
    pair = Candidate(
        id=invoice.id + "|" + event.id,
        invoice=invoice.id,
        event=event.id,
        matched=[],
        missing=[],
        conflicts=[],
        differences=[],
        eligible=False,
        original=original.id if original else None,
    )

    def rule(name: str, known: bool, equal: bool, hard: bool = True) -> None:
        destination = (
            pair.missing
            if not known
            else pair.matched
            if equal
            else pair.conflicts
            if hard
            else pair.differences
        )
        destination.append(name)

    if event.kind in {"refund", "reversal"}:
        rule("original_payment", True, original is not None)
        if original:
            rule(
                "opposite_direction",
                True,
                bool(original.direction and original.direction != event.direction),
            )
            rule("return_currency", True, original.currency == event.currency)
            if original.date_value and event.date_value:
                rule("return_chronology", True, event.date_value >= original.date_value)
    elif event.kind == "payment":
        rule(
            "transaction_reference",
            bool(invoice.reference and event.reference),
            invoice.reference == event.reference,
        )
    rule(
        "invoice_reference",
        bool(invoice.invoice_refs and event.invoice_refs),
        bool(set(invoice.invoice_refs) & set(event.invoice_refs)),
    )
    for source, target in (("buyer", "payer"), ("seller", "recipient")):
        other = source if event.kind in {"credit_note", "debit_note"} else target
        if event.kind in {"refund", "reversal"}:
            other = "payer" if source == "seller" else "recipient"
        decision = links.get(frozenset((party(invoice, source), party(event, other))))
        rule(source, decision in {"same", "distinct"}, decision == "same")
    rule("currency", bool(invoice.currency and event.currency), invoice.currency == event.currency)
    rule("amount", bool(invoice.amount and event.amount), invoice.amount == event.amount, False)
    rule(
        "date",
        bool(invoice.date_value and event.date_value),
        bool(invoice.date_value and event.date_value and invoice.date_value <= event.date_value),
        False,
    )
    if any(issue != "duplicate_candidate" for issue in invoice.issues + event.issues):
        pair.conflicts.append("invalid_source")
    pair.eligible = not pair.conflicts and bool(
        set(pair.matched)
        & {"transaction_reference", "invoice_reference", "buyer", "seller", "original_payment"}
    )
    return pair


def evidence_links(records: list[Record]) -> list[EvidenceLink]:
    links = []
    for left, right in combinations(records, 2):
        if (
            left.kind == right.kind == "payment"
            and left.category != right.category
            and left.reference
            and left.reference == right.reference
        ):
            conflicts = [
                key
                for key in ("amount", "currency", "direction", "date_value")
                if getattr(left, key)
                and getattr(right, key)
                and getattr(left, key) != getattr(right, key)
            ]
            if (
                left.invoice_refs
                and right.invoice_refs
                and set(left.invoice_refs) != set(right.invoice_refs)
            ):
                conflicts.append("invoice_reference")
            links.append(
                EvidenceLink(
                    first=left.id,
                    second=right.id,
                    rule="same_payment_reference",
                    conflicts=conflicts,
                )
            )
        elif "purchase_order" in {left.category, right.category}:
            order, other = (left, right) if left.category == "purchase_order" else (right, left)
            number = next(
                (
                    f.value
                    for f in order.fields
                    if f.path.endswith(".order_number") and f.status == "valid"
                ),
                None,
            )
            if number and any(
                f.path.endswith(".order_reference") and f.status == "valid" and f.value == number
                for f in other.fields
            ):
                links.append(EvidenceLink(first=order.id, second=other.id, rule="order_reference"))
    return links


def candidates(
    records: list[Record], identities: list[IdentityLink]
) -> tuple[list[Candidate], list[Finding], list[EvidenceLink]]:
    links: dict[frozenset[str | None], str] = {
        frozenset((str(x.first), str(x.second))): x.decision for x in identities
    }
    invoices = [r for r in records if r.kind == "invoice"]
    events = [r for r in records if r.kind not in {"invoice", "invalid", "support"}]
    payments = [r for r in events if r.kind == "payment"]
    context = evidence_links(records)
    findings = []
    for link in context:
        for conflict in link.conflicts:
            code = {
                "date_value": "date_mismatch",
                "currency": "unsupported_currency_conversion",
                "amount": "amount_mismatch",
                "direction": "direction_mismatch",
            }.get(conflict, "conflicting_references")
            findings.append(finding(code, [link.first, link.second], "conflict"))
    duplicates: set[str] = set()
    for left, right in combinations(invoices + events, 2):
        if left.kind != right.kind and not {left.kind, right.kind} <= {"refund", "reversal"}:
            continue
        if left.kind == "invoice":
            duplicate = bool(set(left.invoice_refs) & set(right.invoice_refs))
        elif left.kind in {"credit_note", "debit_note"}:
            notes = [
                next(
                    (
                        f.value
                        for f in item.fields
                        if f.path.endswith(".note_number") and f.status == "valid"
                    ),
                    None,
                )
                for item in (left, right)
            ]
            duplicate = bool(notes[0] and notes[0] == notes[1])
        else:
            duplicate = bool(left.reference and left.reference == right.reference) or (
                not (left.reference and right.reference)
                and (left.currency, left.amount, left.date_value)
                == (right.currency, right.amount, right.date_value)
            )
        if duplicate:
            findings.append(finding("duplicate_transaction", [left.id, right.id], "conflict"))
            duplicates.update((left.id, right.id))
    for item in records:
        if item.id in duplicates:
            item.issues.append("duplicate_candidate")
    pairs = []
    for event in events:
        originals = [
            p
            for p in payments
            if event.original_reference and p.reference == event.original_reference
        ]
        original = originals[0] if len(originals) == 1 else None
        for invoice in invoices:
            pair = compare(invoice, event, links, original)
            if invoice.id in duplicates or event.id in duplicates:
                pair.conflicts.append("duplicate_transaction")
                pair.eligible = False
            if (
                set(pair.matched)
                & {
                    "original_payment",
                    "transaction_reference",
                    "invoice_reference",
                    "buyer",
                    "seller",
                    "amount",
                }
                or ("transaction_reference" in pair.conflicts and len(invoices) == 1)
                or ("invoice_reference" in pair.conflicts and len(invoices) == 1)
                or "buyer" in pair.conflicts
                or "seller" in pair.conflicts
            ):
                pairs.append(pair)
                if len(pairs) > 2000:
                    raise ReviewError("Too many comparisons for interactive review.")
    return pairs, findings, context
