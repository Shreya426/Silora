# ADR-008 — Optional pgvector

Future direction · deployment deferred

## Context

Case identifiers, dates and amounts support exact joins.

## Problem

Avoid embeddings without demonstrated retrieval benefit.

## Options evaluated

Relational filters, PostgreSQL text search, pgvector, external vector store.

## Decision

Use indexed SQL first. Defer embeddings and vector indexes.

## Reasons

Exact identifiers and provenance are auditable. pgvector can later reuse tenant RLS and transaction boundaries.

## Trade-offs

Semantic recall may be lower. Embeddings add sensitive derivative data, deletion obligations and model drift.

## When to revisit

Adopt only after measured improvement on labelled queries with tenant-filtered recall and latency tests. Reassess external stores only after capacity evidence.
