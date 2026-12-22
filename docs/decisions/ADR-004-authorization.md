# ADR-004 — RLS, OPA and OpenFGA

Accepted foundation

## Context

Four roles currently map to one workspace membership.

## Problem

Avoid divergent policy data across API and database.

## Options evaluated

Indexed RLS, OPA with policy bundles, OpenFGA relationship tuples.

## Decision

Keep RLS authoritative with small FastAPI permission dependencies. Defer both policy services.

## Reasons

RLS applies to direct Data API access. OPA suits cross-service contextual rules. OpenFGA suits nested delegation and graph traversal.

## Trade-offs

SQL policies require database tests. External decisions introduce synchronization, deployment and latency costs.

## When to revisit

Introduce OPA for independently deployed services sharing contextual rules or OpenFGA for nested groups and object sharing. Keep database isolation.
