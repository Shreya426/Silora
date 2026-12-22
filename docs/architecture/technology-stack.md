# Silora technology architecture

## Operating model

Use a modular monolith with a web process and one API. A workspace contains cases, each connecting source documents to facts, transactions, discrepancies, evidence links, events and versioned reports. Human review and deterministic calculations take priority over generated language. [System map](system-design.md) · [Access model](security.md) · [Deployment](../supabase.md).

## Selected and installed

| Layer | Selection and compatibility | Ownership |
| --- | --- | --- |
| Web | Node 22, Next.js 16 App Router, React 19, strict TypeScript 5, Tailwind 4, shadcn/ui, React Hook Form 7, Zod 4 | Server components, forms and browser interactions. Server actions handle password sign-in and Google OAuth initiation. The callback exchanges a PKCE code. Zod validates form fields. |
| Identity | supabase-js 2 with @supabase/ssr 0.12, Next.js Proxy, Supabase Auth | Per-request cookies, online user verification and own-profile retrieval. SSR is pre-1.0. Pin via lockfile and retest refresh on upgrade. |
| API | Python 3.12, FastAPI, Uvicorn, Pydantic 2, Pydantic Settings, PyJWT with cryptography, HTTPX | Verify constrained asymmetric tokens, resolve current membership under RLS and own domain behavior. Supabase Python SDK is available. HTTPX keeps caller headers request-scoped. |
| Persistence | Supabase CLI 3, PostgreSQL 17 target, PostgREST and private Storage | SQL migrations govern grants, constraints and policies. No additional production store. |
| Checks | Pytest, Ruff, mypy, Vitest, ESLint, Prettier, Playwright, pgTAP | PGlite runs actual PostgreSQL in process for isolated SQL checks with substitute Supabase interfaces. Full CLI tests remain a separate gate. |

npm lockfiles fix resolved versions. The API pyproject pins direct Python dependencies. Browser tests exercise Next and SSR with a synthetic Auth server. Python tests exercise crypto locally. No hosted compatibility or load certification is implied.

## Specialist decisions

[Implementation matrix, licenses and PowerShell commands](specialist-matrix.md)

Each responsibility has one primary implementation. These selections describe future features. No new runtime or service is enabled by this review.

| Responsibility | Primary implementation | Scope |
| --- | --- | --- |
| [Document conversion](document-processing.md) | Docling | Local structure and source mapping. Approve narrow format fallbacks only after a failed fixture |
| [Privacy](privacy-and-pii.md) | Microsoft Presidio | Local detection and redaction with spaCy and Indian recognizers before external inference |
| [Tabular processing](transaction-processing.md) | Polars | Normalization, joins, totals and native Parquet |
| Candidate matching | RapidFuzz | Rank text candidates only. Deterministic Python owns money and decisions |
| [Evidence paths](evidence-graph.md) | NetworkX | Bounded in-memory traversal of authorized PostgreSQL records |
| Investigation orchestration | LangGraph | Stateful control flow with explicit checkpoints and review interrupts |
| [Observability](observability.md) | OpenTelemetry | Trace stages without payloads |
| Database access | PostgREST | User JWT and publishable key with PostgreSQL RLS. No second ORM |

## Adoption gates

| Stage | Initial direction | Deferred alternatives and gate |
| --- | --- | --- |
| Ingestion | Validate file content and benchmark Docling against synthetic fixtures before enabling each format. | Require a measured locator or quality gap before approving any direct fallback. Keep OCR and language assets outside the web and base API. |
| Reconciliation and evidence | Python Decimal or integer minor units, reproducible rules, SQL evidence edges with source locators. | pgvector only after a tenant-filtered retrieval benchmark. No embedding of raw documents by default. |
| Investigation | LangGraph is the sole selected orchestrator. Explicit steps, checkpoints and review interrupts bound model decisions. Groq SDK is installed but inactive behind a planned typed interface. | Reconsider Microsoft Agent Framework only as a replacement for a cross-runtime requirement. LiteLLM only for multi-provider routing. Require input minimization, schema checks and human acceptance of findings. |
| Execution | Durable database jobs with bounded workers when needed. Separate execution retries from reasoning state. | Temporal for long-running compensation. Celery for proven queue scaling. No broker today. |
| Permissions | Active workspace membership and SQL RLS with API dependencies. | OPA for contextual policy across services. OpenFGA for delegated relationship graphs. |

## Maturity, licensing and references

Next.js, React, Tailwind, shadcn/ui, React Hook Form, Zod, FastAPI and Pydantic are established permissively licensed projects. TypeScript uses Apache-2.0. PostgreSQL and pgvector use the PostgreSQL License. Supabase combines open-source components with a managed service. Hosting, model inference, model weights and enterprise features have separate terms. Review transitive notices and version-specific licenses at release. In particular PyMuPDF is dual AGPL/commercial, so clear licensing or choose an alternative before shipping it.

LangGraph, Microsoft Agent Framework and Docling are open-source projects with MIT-licensed core code. Benchmark their evolving integrations before pinning. OPA and OpenFGA are Apache-2.0 policy projects with distinct data models. Temporal's open-source server adds a significant operating burden. LiteLLM core and enterprise features require separate review. No uninstalled candidate is asserted to work with this lockfile.

- [Next.js Proxy](https://nextjs.org/docs/app/api-reference/file-conventions/proxy), [Supabase SSR](https://supabase.com/docs/guides/auth/server-side/nextjs), [JWT rotation](https://supabase.com/docs/guides/auth/signing-keys), [RLS](https://supabase.com/docs/guides/database/postgres/row-level-security), [Storage permissions](https://supabase.com/docs/guides/storage/security/permissions).
- [OPA](https://github.com/open-policy-agent/opa), [OpenFGA](https://github.com/openfga/openfga), [pgvector](https://github.com/pgvector/pgvector), [Temporal](https://github.com/temporalio/temporal).
- [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview), [Microsoft Agent Framework](https://learn.microsoft.com/en-us/agent-framework/overview/), [Groq SDK](https://github.com/groq/groq-python), [LiteLLM](https://github.com/BerriAI/litellm), [Docling](https://github.com/docling-project/docling), [PyMuPDF](https://github.com/pymupdf/PyMuPDF).

See [ADRs 001–010](../decisions/) for alternatives and revisit conditions.
