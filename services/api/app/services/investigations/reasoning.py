from itertools import pairwise

from app.services.intelligence.network import path_between

from .contracts import Claim, Intent
from .retrieval import Context


def ledger(ctx: Context, intent: Intent, extended: bool) -> tuple[list[Claim], list[str]]:
    key = ctx.focus
    s = ctx.snapshot
    invoice = ctx.records[key]
    balance = next(b for b in s.balances if b.record == key)
    pairs = [p for p in s.candidates if p.invoice == key]
    confirmed = [p for p in pairs if p.id in s.decisions and s.decisions[p.id].action == "confirm"]
    refs = list(dict.fromkeys([key] + [p.event for p in confirmed]))
    claims: list[Claim] = []
    gaps: list[str] = []
    if balance.remaining is not None:
        claims.append(
            Claim(
                kind="fact",
                source="balance/" + key,
                references=refs,
                text=f"Invoice {', '.join(invoice.invoice_refs)} · {balance.status.replace('_', ' ')} · {invoice.currency} · total {invoice.amount}, paid {balance.paid}, returned {balance.returned}, adjustments {balance.adjustments}, fees {balance.fees}, remaining {balance.remaining}.",
            )
        )
    else:
        gaps.append("Review invoice fields before relying on a balance.")
    paid = False
    for pair in pairs:
        event = ctx.records[pair.event]
        decision = s.decisions.get(pair.id)
        if decision:
            claims.append(
                Claim(
                    kind="decision",
                    source=str(decision.request_id),
                    references=[key, event.id],
                    text=f"Reviewer action · {decision.action} · {event.kind} {decision.amount if decision.amount is not None else ''} {event.currency or ''}",
                )
            )
        if not decision or decision.action == "defer":
            claims.append(
                Claim(
                    kind="candidate",
                    source=pair.id,
                    references=[key, event.id],
                    text=f"Unconfirmed {event.kind} comparison. Matching fields · {', '.join(pair.matched) or 'none'}. Conflicts · {', '.join(pair.conflicts) or 'none'}.",
                )
            )
        if event.kind != "payment" or (decision and decision.action == "reject"):
            continue
        if decision and decision.action == "confirm":
            paid = True
        if not extended or event.category == "bank_statement":
            continue
        links = [
            link
            for link in s.links
            if event.id in (link.first, link.second)
            and ctx.records[link.second if link.first == event.id else link.first].category
            == "bank_statement"
        ]
        for link in links:
            claims.append(
                Claim(
                    kind="contradiction" if link.conflicts else "candidate",
                    source=link.rule,
                    references=[link.first, link.second],
                    text="Bank corroboration requires review · "
                    + link.rule.replace("_", " ")
                    + " · "
                    + ", ".join(link.conflicts),
                )
            )
        gaps.append(
            "Verify the bank statement link."
            if links
            else "Supply the bank statement entry for this payment."
        )
    if not paid:
        gaps.append("No confirmed payment allocation. Check payment proof and bank records.")
    related_events = {p.event for p in pairs if extended}
    for f in s.findings:
        if (
            key in f.records
            or any(x in refs or x in related_events for x in f.records)
            and f.kind == "conflict"
            and not any(ctx.records[x].kind == "invoice" for x in f.records)
        ):
            claims.append(
                Claim(
                    kind="contradiction" if f.kind == "conflict" else "finding",
                    source=f.id,
                    references=f.records,
                    text=f.code.replace("_", " ")
                    + (" · marked resolved" if f.resolved else " · review required"),
                )
            )
    if intent == "discrepancy" and not any(c.kind in ("contradiction", "finding") for c in claims):
        gaps.append("No corresponding discrepancy finding. A cause cannot be established.")
    return claims, list(dict.fromkeys(gaps))


def relationships(ctx: Context, intent: Intent) -> tuple[list[Claim], list[str]]:
    if not ctx.run:
        return [], ["Select a current financial analysis."]
    a = ctx.run.analysis
    labels = {n.id: n.label for n in a.nodes}
    claims: list[Claim] = []
    gaps: list[str] = []
    if ctx.target and intent == "relationship":
        path = path_between(a, ctx.focus, ctx.target)
        if len(path) < 2:
            gaps.append("No confirmed connecting path in this observation window.")
        for x, y in pairwise(path):
            edge = next(e for e in a.edges if e.confirmed and {e.source, e.target} == {x, y})
            claims.append(
                Claim(
                    kind="fact",
                    source=f"{x}/{y}",
                    references=edge.records,
                    text=f"{labels[x]} ↔ {labels[y]} · {edge.relation.replace('_', ' ')} · documented association, not direction of funds.",
                )
            )
        if claims:
            return claims, gaps
    if intent == "relationship":
        for e in a.edges:
            if (
                ctx.focus not in (e.source, e.target)
                or ctx.target
                and ctx.target not in (e.source, e.target)
            ):
                continue
            claims.append(
                Claim(
                    kind="fact"
                    if e.confirmed
                    else "decision"
                    if e.relation == "distinct"
                    else "candidate",
                    source=f"{e.source}/{e.target}",
                    references=e.records,
                    text=f"{labels[e.source]} · {e.relation.replace('_', ' ')} · {labels[e.target]}"
                    + (" (unconfirmed link)" if not e.confirmed else ""),
                )
            )
        if ctx.target:
            return claims, gaps
    direct = {
        e.target
        for e in a.edges
        if e.confirmed
        and e.source == ctx.focus
        and e.relation in ("uses_account", "has_identifier")
    }
    for f in sorted(
        a.findings,
        key=lambda item: (
            item.subject != ctx.focus,
            item.subject not in direct,
            item.category == "coverage",
        ),
    ):
        if not f.records or (
            intent == "relationship" and f.category not in ("relationship", "network")
        ):
            continue
        if (
            f.subject != ctx.focus
            and f.subject not in direct
            and not ctx.refs.intersection(f.records)
        ):
            continue
        if f.category == "coverage":
            gaps.append("Insufficient baseline coverage. Check historical records.")
            continue
        association = (
            "Direct subject"
            if f.subject == ctx.focus
            else f"Confirmed link from {labels[ctx.focus]}"
            if f.subject in direct
            else "Related evidence only"
        )
        claims.append(
            Claim(
                kind="finding",
                source=f.id,
                references=f.records,
                text=f"{association} · {labels.get(f.subject, f.subject)} · {f.rule.replace('_', ' ')} (v{f.version}). Observed {f.observed} {f.currency or ''} · baseline {f.baseline}. {f.explanation}",
            )
        )
        for d in ctx.run.decisions:
            if d.finding == f.id:
                claims.append(
                    Claim(
                        kind="decision",
                        source=f.id,
                        references=f.records,
                        text=f"{d.at.isoformat()} · reviewer {d.action}",
                    )
                )
    if any(f.rule == "shared_account" and f.subject in direct for f in a.findings):
        gaps.append(
            "Request account ownership evidence or a collection mandate. Shared details alone do not establish control."
        )
    if not claims:
        gaps.append(
            "No supported finding for this selection. Check the period and identity evidence."
        )
    elif intent == "anomaly":
        gaps.append("The rule cannot establish intent. Check business context and missing records.")
    return claims, gaps


def reason(ctx: Context, intent: Intent, extended: bool) -> tuple[list[Claim], list[str]]:
    if intent == "unknown":
        return [], [
            "Insufficient evidence for this request. Ask about a documented transaction, finding or connection."
        ]
    if not ctx.focus:
        return [], [
            "Select one invoice or graph subject. No unique supporting record was identified."
        ]
    if intent in ("anomaly", "relationship"):
        return relationships(ctx, intent)
    return ledger(ctx, intent, extended)
