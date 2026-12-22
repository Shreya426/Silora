from collections import defaultdict
from hashlib import sha256
from typing import Any

import networkx as nx  # type: ignore[import-untyped]

from app.schemas.intelligence import Analysis, Finding, Movement


def emit(
    a: Analysis,
    category: str,
    rule: str,
    subject: str,
    observed: str,
    baseline: str,
    explanation: str,
    records: list[str],
    currency: str | None = None,
    parts: list[str] | None = None,
) -> None:
    refs = sorted(set(records))
    key = sha256(repr((rule, subject, currency, refs)).encode()).hexdigest()[:24]
    a.findings.append(
        Finding.model_validate(
            {
                "id": key,
                "category": category,
                "rule": rule,
                "subject": subject,
                "observed": observed,
                "baseline": baseline,
                "explanation": explanation,
                "records": refs,
                "currency": currency,
                "constituents": parts or [],
            }
        )
    )


def confirmed_graph(a: Analysis) -> Any:
    graph = nx.Graph()
    graph.add_nodes_from(n.id for n in a.nodes)
    for e in a.edges:
        if e.confirmed:
            graph.add_edge(e.source, e.target)
    return graph


def path_between(a: Analysis, source: str, target: str) -> list[str]:
    graph = confirmed_graph(a)
    if source not in graph or target not in graph or not nx.has_path(graph, source, target):
        return []
    return list(nx.shortest_path(graph, source, target))


def associations(a: Analysis) -> dict[str, str]:
    # A direct reviewed hub may represent its neighbours for grouping only.
    same = nx.Graph()
    distinct = set()
    for e in a.edges:
        if e.relation == "same" and e.confirmed:
            same.add_edge(e.source, e.target)
        if e.relation == "distinct":
            distinct.add((e.source, e.target))
    anchors = {}
    for group in nx.connected_components(same):
        if any(x in group and y in group for x, y in distinct):
            continue
        hubs = sorted(k for k in group if same.degree[k] == len(group) - 1)
        if hubs:
            anchors.update(dict.fromkeys(group, hubs[0]))
    return anchors


def network(a: Analysis, flows: list[Movement]) -> None:
    graph = confirmed_graph(a)
    components = {
        key: i for i, group in enumerate(nx.connected_components(graph), 1) for key in group
    }
    degree = nx.degree_centrality(graph)
    bridges = nx.betweenness_centrality(graph) if len(graph) <= 180 else {}
    for n in a.nodes:
        n.degree = graph.degree[n.id]
        n.centrality = degree[n.id]
        n.bridge = bridges.get(n.id)
        n.component = components[n.id]
    a.metrics.update(
        components=str(len(set(components.values()))),
        density=f"{nx.density(graph):.4f}",
        confirmed_edges=str(graph.number_of_edges()),
    )
    anchors = associations(a)
    dates = {r.record: r.day for r in a.evidence}
    for n in a.nodes:
        if n.kind not in {"account", "identifier"}:
            continue
        owners = {
            anchors.get(e.source, e.source) for e in a.edges if e.target == n.id and e.confirmed
        }
        if len(owners) > 1 and any(
            dates[k] and str(dates[k]) >= str(a.window.start) for k in n.records
        ):
            emit(
                a,
                "relationship",
                "shared_" + n.kind,
                n.id,
                str(len(owners)),
                "2 or more party observations",
                "Confirmed records use the same "
                + n.kind
                + ". Check party identity and ownership separately.",
                n.records,
            )
    groups: dict[str, list[Movement]] = defaultdict(list)
    for f in flows:
        if f.sender and f.receiver:
            groups[f.currency].append(f)
    for currency, events in groups.items():
        prior, current = nx.DiGraph(), nx.DiGraph()
        refs: dict[tuple[str, str], list[str]] = defaultdict(list)
        for f in events:
            if not f.sender or not f.receiver:
                continue
            x, y = anchors.get(f.sender, f.sender), anchors.get(f.receiver, f.receiver)
            if f.day < a.window.start:
                prior.add_edge(x, y)
            else:
                current.add_edge(x, y)
                refs[x, y].extend(f.sources)
        if prior and current:
            a.metrics[currency + " density prior / current"] = (
                f"{nx.density(prior):.3f} / {nx.density(current):.3f}"
            )
            if (
                len(prior) >= 3
                and len(current) >= 3
                and nx.density(current) > 2 * nx.density(prior)
            ):
                emit(
                    a,
                    "network",
                    "density_change",
                    currency,
                    str(nx.density(current)),
                    str(nx.density(prior)),
                    "Directed edge density more than doubled across active party sets.",
                    [r for f in events for r in f.sources],
                    currency,
                )
        for key in current:
            incoming = sorted(current.predecessors(key))
            outgoing = sorted(current.successors(key))
            if len(incoming) >= 2:
                emit(
                    a,
                    "relationship",
                    "common_counterparty",
                    key,
                    str(len(incoming)),
                    "2 or more senders",
                    "Several payer observations share a recipient.",
                    [r for x in incoming for r in refs[x, key]],
                    currency,
                )
            routes = [(x, y) for x in incoming for y in outgoing if len({x, key, y}) == 3]
            if routes:
                emit(
                    a,
                    "network",
                    "indirect_path",
                    key,
                    str(len(routes)),
                    "two directed steps",
                    "Incoming and outgoing payments share a reviewed intermediary. This does not establish onward transfer of the same funds.",
                    [ref for x, y in routes for ref in refs[x, key] + refs[key, y]],
                    currency,
                )
            for dest in outgoing:
                pair_events = [
                    f
                    for f in events
                    if f.day >= a.window.start
                    and f.sender
                    and f.receiver
                    and anchors.get(f.sender, f.sender) == key
                    and anchors.get(f.receiver, f.receiver) == dest
                ]
                if len(pair_events) >= 3:
                    emit(
                        a,
                        "network",
                        "repeated_flow",
                        key,
                        str(len(pair_events)),
                        "3 direct payments to one recipient",
                        "Multiple confirmed payments connect this pair. No onward movement is inferred.",
                        refs[key, dest],
                        currency,
                    )
                if current.has_edge(dest, key) and key < dest:
                    emit(
                        a,
                        "network",
                        "reciprocal_payments",
                        key,
                        "both directions",
                        "two directed edges",
                        "The reviewed parties paid each other during this window.",
                        refs[key, dest] + refs[dest, key],
                        currency,
                    )
        if prior:
            for group in nx.weakly_connected_components(current):
                if len(group) >= 3 and group.isdisjoint(prior):
                    emit(
                        a,
                        "network",
                        "new_cluster",
                        min(group),
                        str(len(group)),
                        "no prior overlapping nodes",
                        "Newly observed connected group within available evidence.",
                        [r for (x, _), items in refs.items() if x in group for r in items],
                        currency,
                    )
