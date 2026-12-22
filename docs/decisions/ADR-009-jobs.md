# ADR-009 — Background execution

Local contracts and worker implemented · hosted deployment deferred

## Context

Future parsing and investigation may outlive HTTP requests.

## Problem

Recover failed jobs without duplicate evidence or lost approvals.

## Options evaluated

FastAPI background tasks, PostgreSQL-backed worker, Celery with broker, Temporal.

## Decision

Use a [durable PostgreSQL job and attempt history](../architecture/document-intelligence-foundation.md) with a bounded worker in a later milestone. Row locks coordinate claims and an owner and generation check prevents stale publication. Use the existing database without an additional broker.

## Reasons

In-process work suits disposable notifications. Durable jobs need leases, idempotency keys, retry limits and failure inspection. Temporal offers persisted orchestration across long waits.

## Trade-offs

A worker adds queue monitoring. Temporal adds operations, replay constraints and workflow versioning. LangGraph state alone does not guarantee scheduling.

## When to revisit

Consider Temporal for multi-day compensation and cross-service recovery. Consider broker workers for proven queue throughput bottlenecks.

## Phase 4.4 update

[The local worker](../document-worker.md) uses PostgreSQL leases, a dedicated role, short psycopg transactions and bounded execution lanes. The API uses the existing user-scoped PostgREST repositories. No queue server is required. Hosted grants and deployment remain pending.
