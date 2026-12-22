# ADR-002 — Supabase PostgreSQL and Storage

Accepted foundation

## Context

A case joins monetary records, evidence and private bytes.

## Problem

Maintain relational integrity without operating multiple stores.

## Options evaluated

Supabase, independently managed PostgreSQL plus S3, document database.

## Decision

Use Supabase PostgreSQL with versioned SQL and three private buckets. Keep caller-scoped PostgREST via HTTPX as the API access path. Use invoker RPCs for future multi-statement transactions where appropriate. The existing SDK is available without adding a second repository layer.

## Reasons

Composite foreign keys and numeric amounts fit the data. Object bytes stay out of database backups.

## Trade-offs

SQLAlchemy Core would offer composable SQL but requires a separate driver, transaction-local verified identity and role management, pool reset tests and a non-bypass database role. Reconsider only for a measured query gap that SQL functions cannot solve. Storage and database restores need coordination. Hosted quotas, egress and residency need review.

## When to revisit

Restore drills miss targets, residency conflicts or storage spend exceeds a separately priced alternative.
