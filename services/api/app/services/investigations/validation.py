from .contracts import Citation, Claim, Intent
from .reasoning import reason
from .retrieval import Context


def verify_support(ctx: Context, intent: Intent, claim: Claim) -> None:
    """Check primary keys and exact membership independently of the text renderer."""
    evidence = set(claim.references)
    if not evidence or not evidence.issubset(ctx.records):
        raise ValueError("Missing primary evidence")
    if intent in ("relationship", "anomaly"):
        if not ctx.run:
            raise ValueError("Missing analysis")
        graph = ctx.run.analysis
        if not evidence.issubset(e.record for e in graph.evidence):
            raise ValueError("Outside observation period")
        for f in graph.findings:
            if f.id == claim.source and set(f.records) == evidence:
                if (
                    claim.kind == "finding"
                    and f.observed in claim.text
                    and f.baseline in claim.text
                ):
                    return
                if claim.kind == "decision" and any(
                    d.finding == f.id and d.action in claim.text for d in ctx.run.decisions
                ):
                    return
        for e in graph.edges:
            if claim.source not in (
                f"{e.source}/{e.target}",
                f"{e.target}/{e.source}",
            ) or evidence != set(e.records):
                continue
            if e.relation.replace("_", " ") not in claim.text:
                continue
            if claim.kind == (
                "fact" if e.confirmed else "decision" if e.relation == "distinct" else "candidate"
            ):
                return
        raise ValueError("Unverified relationship or finding")
    ledger = ctx.snapshot
    if claim.kind == "fact" and claim.source == "balance/" + ctx.focus:
        balance = next(b for b in ledger.balances if b.record == ctx.focus)
        allocated = {
            p.event
            for p in ledger.candidates
            if p.invoice == ctx.focus
            and p.id in ledger.decisions
            and ledger.decisions[p.id].action == "confirm"
        }
        if (
            evidence == allocated | {ctx.focus}
            and balance.remaining is not None
            and f"remaining {balance.remaining}." in claim.text
        ):
            return
    for p in ledger.candidates:
        if {p.invoice, p.event} != evidence or p.invoice != ctx.focus:
            continue
        d = ledger.decisions.get(p.id)
        if (
            claim.kind == "decision"
            and d
            and str(d.request_id) == claim.source
            and d.action in claim.text
        ):
            return
        if claim.kind == "candidate" and (not d or d.action == "defer") and claim.source == p.id:
            return
    for issue in ledger.findings:
        if (
            issue.id == claim.source
            and evidence == set(issue.records)
            and claim.kind == ("contradiction" if issue.kind == "conflict" else "finding")
        ):
            return
    for link in ledger.links:
        if (
            evidence == {link.first, link.second}
            and claim.source == link.rule
            and claim.kind == ("contradiction" if link.conflicts else "candidate")
        ):
            return
    raise ValueError("Unsupported ledger projection")


def validate(ctx: Context, intent: Intent, claims: list[Claim], extended: bool) -> list[Citation]:
    if (
        not claims
        or len(claims) > 60
        or sum(len(c.model_dump_json().encode()) for c in claims) > 24000
    ):
        raise ValueError("Narrow the question")
    allowed, _ = reason(ctx, intent, extended)
    if claims != allowed:
        raise ValueError("Unsupported statement or omitted context")
    for claim in claims:
        verify_support(ctx, intent, claim)
    keys = list(dict.fromkeys(key for c in claims for key in c.references))
    if len(keys) > 100 or any(k not in ctx.records for k in keys):
        raise ValueError("Unknown citation")
    citations = [ctx.citation(k) for k in keys]
    if (
        any(not c.facts for c in citations)
        or sum(len(c.model_dump_json().encode()) for c in citations) > 64000
    ):
        raise ValueError("Invalid citation set")
    return citations
