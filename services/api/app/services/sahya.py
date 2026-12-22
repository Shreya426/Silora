"""Read-only reference ledger. All verified accounts receive the same immutable edition."""

import json
from decimal import Decimal
from functools import lru_cache
from typing import Any, Literal, cast
from uuid import UUID

import networkx as nx  # type: ignore[import-untyped]

from app.schemas.reconciliation import Candidate, Command, Record
from app.services.reconciliation.settlement import allocate

# Invoice, buyer, gross INR, dated entries and review disposition.
BOOK = [
    (
        "INV-241",
        "Kaveri Pumps",
        480000,
        [
            (3, "payment", 160000),
            (7, "payment", 120000),
            (9, "credit_note", 20000),
            (12, "candidate", 180000),
        ],
        "Request remittance advice for the transfer without an invoice reference.",
    ),
    (
        "INV-242",
        "Deccan Drives",
        325000,
        [(5, "payment", 325000), (10, "reversal", 65000)],
        "Request the bank reversal advice and reconcile the returned portion.",
    ),
    (
        "INV-243",
        "Malnad Works",
        235000,
        [(6, "payment", 235000)],
        "Retain the transfer reference with the closed case.",
    ),
    (
        "INV-244",
        "Nila Tools",
        195000,
        [(8, "payment", 95000), (11, "debit_note", 5000)],
        "Verify the freight adjustment against the purchase order.",
    ),
    (
        "INV-245",
        "Kaveri Pumps",
        315000,
        [(14, "payment", 315000)],
        "Retain the confirmed allocation separately from the open invoice.",
    ),
    (
        "INV-246",
        "Arka Castings",
        140000,
        [],
        "Request a bank statement covering the invoice period.",
    ),
]


def build() -> dict[str, Any]:
    records: dict[str, Record] = {}
    pairs = []
    decisions = {}
    rows: list[dict[str, Any]] = []
    graph = nx.Graph()
    issuer = "Sahya Industrial Supplies"
    for i, (inv, buyer, gross, entries, action) in enumerate(BOOK):
        for j, (day, kind, value) in enumerate([(i + 1, "invoice", gross), *entries]):
            key = inv if not j else f"{kind[:3].upper()}-{241 + i}-{j}"
            candidate = kind == "candidate"
            category = "payment" if candidate else kind
            uid = UUID(int=len(rows) + 1)
            if category not in ("invoice", "payment", "reversal", "credit_note", "debit_note"):
                raise ValueError("Unexpected ledger category")
            records[key] = Record(
                id=key,
                document=uid,
                extraction=uid,
                version=1,
                revision=0,
                category=category,
                kind=cast(
                    Literal["invoice", "payment", "reversal", "credit_note", "debit_note"], category
                ),
                amount=Decimal(value),
                currency="INR",
            )
            rows.append(
                {
                    "id": key,
                    "invoice": inv,
                    "buyer": buyer,
                    "day": day,
                    "kind": category,
                    "amount": value,
                    "status": "Suggested" if candidate else "Issued" if not j else "Confirmed",
                }
            )
            graph.add_node(
                key, kind="adjustment" if "note" in kind or kind == "reversal" else category
            )
            if not j:
                for name, role in [(buyer, "customer"), (issuer, "supplier")]:
                    graph.add_node(name, kind=role)
                    graph.add_edge(
                        name,
                        key,
                        relation="billed_to" if name == buyer else "issued_by",
                        confirmed=True,
                        records=[key],
                    )
                continue
            graph.add_edge(
                inv,
                key,
                relation="possible_payment" if candidate else kind,
                confirmed=not candidate,
                records=[inv, key],
            )
            target = inv + "|" + key
            pairs.append(
                Candidate(
                    id=target,
                    invoice=inv,
                    event=key,
                    matched=[] if candidate else ["reference"],
                    missing=["reference"] if candidate else [],
                    conflicts=[],
                    differences=[],
                    eligible=not candidate,
                    original=f"PAY-{241 + i}-1" if kind == "reversal" else None,
                )
            )
            if not candidate:
                decisions[target] = Command(
                    request_id=uid,
                    version=1,
                    digest="0" * 64,
                    action="confirm",
                    target=target,
                    amount=Decimal(value),
                )
    balances = allocate(records, pairs, decisions)
    cases = [
        dict(
            id=inv, buyer=buyer, gross=gross, action=action, **balances[inv].model_dump(mode="json")
        )
        for inv, buyer, gross, _, action in BOOK
    ]

    def total(field: str) -> str:
        return str(sum(Decimal(c[field]) for c in cases))

    assert total("remaining") == "490000" and balances["CAN-241-4"].status == "unmatched"
    confirmed = nx.Graph([(u, v) for u, v, d in graph.edges(data=True) if d["confirmed"]])
    confirmed.add_nodes_from(graph)
    components = {n: i for i, group in enumerate(nx.connected_components(confirmed)) for n in group}
    centrality = nx.degree_centrality(confirmed)
    nodes = [
        {
            "id": n,
            "label": n,
            "kind": d["kind"],
            "records": sorted({r for e in graph[n].values() for r in e["records"]}),
            "degree": confirmed.degree(n),
            "component": components[n],
            "centrality": centrality[n],
            "bridge": None,
        }
        for n, d in graph.nodes(data=True)
    ]
    reviews = {}
    for case in cases:
        reference = case["id"]
        case_rows = [r for r in rows if r["invoice"] == reference]
        pending = any(r["status"] == "Suggested" for r in case_rows)
        returned = Decimal(case["returned"]) > 0
        settled = Decimal(case["remaining"]) == 0
        reviews[reference] = {
            "priority": "Closed" if settled else "High" if pending or returned else "Normal",
            "objective": f"Verify settlement of {reference} for {case['buyer']}",
            "question": "Can the unallocated transfer be linked to this invoice?"
            if pending
            else "Did the reversal reopen the balance?"
            if returned
            else "Which records support the current balance?",
            "decision": "Keep the transfer unallocated until its invoice reference is verified."
            if pending
            else "Reopen the returned portion of the payment."
            if returned
            else "Close the invoice with its confirmed receipt."
            if settled
            else "Leave the outstanding amount open.",
            "evidence": "Receipt missing"
            if len(case_rows) == 1
            else "Remittance advice missing"
            if pending
            else "Reversal advice required"
            if returned
            else "Receipt linked"
            if settled
            else "Follow-up required",
            "citations": [r["id"] for r in case_rows],
            "reviewed": max(r["day"] for r in case_rows),
        }
    sources = {}
    for row in rows:
        bank = row["kind"] in ("payment", "reversal")
        sources[row["id"]] = {
            "location": f"December bank statement · entry {row['id']}"
            if bank
            else f"{row['id']}.pdf · page 1",
            "validation": "Missing invoice reference. Allocation withheld."
            if row["status"] == "Suggested"
            else "Return linked to the original receipt."
            if row["kind"] == "reversal"
            else "Amount and reference present.",
            "privacy": "Account identifiers withheld" if bank else "Business fields only",
            "direction": ("Outgoing return" if row["kind"] == "reversal" else "Incoming receipt")
            if bank
            else "Non-cash entry",
        }
    return {
        "summary": {
            "disputed": str(
                sum(
                    Decimal(c["remaining"]) for c in cases if reviews[c["id"]]["priority"] == "High"
                )
            ),
            "settled": sum(c["status"] == "settled" for c in cases),
            "pending": sum(r["status"] == "Suggested" for r in rows),
        },
        "reviews": reviews,
        "sources": sources,
        "issuer": issuer,
        "path": nx.shortest_path(confirmed, "PAY-241-1", "PAY-245-1"),
        "cases": cases,
        "rows": sorted(rows, key=lambda x: x["day"]),
        "totals": {k: total(k) for k in ["gross", "paid", "returned", "adjustments", "remaining"]},
        "nodes": nodes,
        "edges": [dict(source=u, target=v, **d) for u, v, d in graph.edges(data=True)],
    }


@lru_cache(maxsize=1)
def edition() -> bytes:
    return json.dumps(build(), allow_nan=False).encode()
