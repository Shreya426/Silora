"""Source observations stay distinct. Only explicit pair decisions connect them."""

from collections import Counter, defaultdict

from app.schemas.intelligence import Analysis, Binding, Edge, Evidence, Movement, Node, Window
from app.schemas.reconciliation import Inputs, Snapshot

ROLES = {
    "buyer": "customer",
    "seller": "supplier",
    "payer": "payer",
    "recipient": "recipient",
    "vendor": "vendor",
    "individual": "individual",
    "organization": "organization",
    "account_holder": "account_holder",
}


def build(
    window: Window, inputs: Inputs, snapshot: Snapshot, bindings: list[Binding]
) -> tuple[Analysis, list[Movement]]:
    extras = {b.extraction: b for b in bindings}
    nodes: dict[str, Node] = {}
    edges: dict[tuple[str, str, str], Edge] = {}
    evidence = []
    excluded: Counter[str] = Counter()
    parties: dict[str, dict[str, str]] = defaultdict(dict)

    def link(
        first: str, second: str, relation: str, refs: list[str], confirmed: bool = True
    ) -> None:
        key = (first, second, relation)
        if key not in edges:
            edges[key] = Edge(
                source=first, target=second, relation=relation, records=[], confirmed=confirmed
            )
        edges[key].records = sorted(set(edges[key].records + refs))

    def node(key: str, kind: str, label: str, record: str) -> None:
        if key not in nodes:
            nodes[key] = Node.model_validate(
                {"id": key, "kind": kind, "label": label[:70], "records": []}
            )
        if record not in nodes[key].records:
            nodes[key].records.append(record)

    for r in snapshot.records:
        if r.issues or r.kind == "invalid":
            excluded["invalid_or_unreviewed"] += 1
            continue
        if not r.date_value or not window.since <= r.date_value <= window.end:
            excluded["undated_or_outside"] += 1
            continue
        extra = extras.get(r.extraction)
        evidence.append(
            Evidence(
                record=r.id,
                document=r.document,
                extraction=r.extraction,
                version=r.version,
                revision=r.revision,
                facts=[f.id for f in r.fields] + (extra.facts if extra else []),
                day=r.date_value,
                category=r.category,
                amount=r.amount,
                currency=r.currency,
            )
        )
        kind = (
            "transaction"
            if r.category == "bank_statement"
            else r.kind
            if r.kind in {"invoice", "payment", "support"}
            else "adjustment"
        )
        node(
            r.id,
            kind,
            r.category.replace("_", " ")
            + " "
            + (r.reference or ", ".join(r.invoice_refs) or r.id[:7]),
            r.id,
        )
        for f in r.fields:
            role = f.path.split(".")[-1]
            if role not in ROLES or f.status != "valid" or not f.value:
                continue
            key = str(f.id)
            parties[r.id][role] = key
            node(key, ROLES[role], f.value, r.id)
            relation = {
                "seller": "issues" if r.kind == "invoice" else "listed_on",
                "buyer": "billed_on",
                "payer": "pays" if r.kind == "payment" else "listed_on",
                "recipient": "receives" if r.kind == "payment" else "listed_on",
            }.get(role, "listed_on")
            link(key, r.id, relation, [r.id])
        if extra:
            owner = parties[r.id].get("seller" if r.kind == "invoice" else "account_holder")
            for value, category in [(extra.account, "account"), (extra.identifier, "identifier")]:
                if value and owner:
                    resource = category + ":" + str(value)
                    node(resource, category, category.title() + " " + str(value)[:7], r.id)
                    link(
                        owner,
                        resource,
                        "uses_account" if category == "account" else "has_identifier",
                        [r.id],
                    )
    for identity in inputs.identities:
        x, y = str(identity.first), str(identity.second)
        if x in nodes and y in nodes:
            link(
                x,
                y,
                identity.decision,
                sorted(set(nodes[x].records + nodes[y].records)),
                identity.decision == "same",
            )
    by_event: dict[str, list[str]] = defaultdict(list)
    for pair in snapshot.candidates:
        if pair.event not in nodes or pair.invoice not in nodes:
            continue
        decision = snapshot.decisions.get(pair.id)
        confirmed = bool(decision and decision.action == "confirm")
        if confirmed or (pair.eligible and (not decision or decision.action == "defer")):
            link(
                pair.event,
                pair.invoice,
                "allocated_to" if confirmed else "candidate",
                [pair.event, pair.invoice],
                confirmed,
            )
        if confirmed:
            by_event[pair.event].append(pair.invoice)
    movements = []
    balances = {b.record: b for b in snapshot.balances}
    for r in snapshot.records:
        if r.id not in nodes or r.kind != "payment":
            continue
        balance = balances[r.id]
        if (
            balance.status != "allocated"
            or balance.returned
            or not by_event[r.id]
            or not r.amount
            or not r.currency
            or not r.date_value
        ):
            excluded["unsettled_or_returned"] += 1
            continue
        sender = parties[r.id].get("payer")
        receiver = parties[r.id].get("recipient")
        if not (sender or receiver):
            excluded["no_explicit_payment_party"] += 1
            continue
        movements.append(
            Movement(
                record=r.id,
                sender=sender,
                receiver=receiver,
                day=r.date_value,
                currency=r.currency,
                amount=r.amount,
                sources=[r.id, *sorted(by_event[r.id])],
            )
        )
    return Analysis(
        window=window,
        evidence=evidence,
        nodes=list(nodes.values()),
        edges=list(edges.values()),
        findings=[],
        exclusions=dict(excluded),
        metrics={},
    ), movements
