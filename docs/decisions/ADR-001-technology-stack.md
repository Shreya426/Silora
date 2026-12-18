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
