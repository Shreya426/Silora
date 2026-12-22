# ADR-001: Technology stack

- Status: Accepted for foundation; revisit during implementation.
- Date: 2026-12-18

## Context
Silora needs document workflows, evidence provenance, tenant isolation, and language understanding while keeping reconciliation auditable.

## Decision
Use Next.js App Router/TypeScript in `apps/web`, FastAPI/Pydantic in `services/api`, Supabase PostgreSQL/Auth/private Storage, and a backend-only AI provider interface with Groq as the initial adapter. Store evidence relationships relationally. Keep financial arithmetic and rules deterministic.

## Rationale and trade-offs
This creates clear browser/server boundaries and a relational source of truth. Two runtimes require a typed HTTP contract and separate deployment. RLS needs careful review. Groq strict JSON schema is model-limited; model changes need compatibility checks. Hosted Supabase and model usage may incur charges; local Supabase requires Docker. No paid plan is mandatory to read the repository.

## Follow-up
Pin supported dependency versions when manifests are created. Confirm data processing terms, cost limits, retention, file constraints, and structured output model availability before production.

## Problem
Keep document parsing, privileged access and deterministic money calculations outside the browser while retaining a typed, interactive interface.

## Options evaluated
A Next-only stack would require porting Python libraries. Distributed services add network hops and identity propagation before scale demands them. A modular Next.js and FastAPI application keeps one domain boundary.

## Reasons
The App Router supports request-specific SSR cookies. FastAPI exposes typed contracts and a common Python runtime for validation and future parsing.

## Trade-offs
Two deployments require coordinated API compatibility and exact CORS origins. Keep service modules independently testable.

## When to revisit
Split a service only after measurable isolation, scaling or release needs. Reconsider the browser contract when supporting another client.
