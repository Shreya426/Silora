# System design

```mermaid
flowchart LR
 U[User] --> WEB[Next.js App Router<br/>Dashboard and product modules]
 WEB -->|Supabase SSR session| AUTH[Supabase Auth]
 WEB -->|bearer JWT| API[FastAPI API<br/>auth, validation, orchestration]
 API --> AUTHZ[JWT verification + workspace membership]
 WEB -->|Own profile via caller RLS| DB
 AUTHZ --> DB[(Supabase PostgreSQL<br/>RLS + provenance)]
 AUTHZ --> FILES[Original validation and integrity checks]
 FILES --> STORE[Private Supabase Storage]
 AUTHZ -->|enqueue, status, cancel| DB
 DB -->|lease and scoped input| WORKER[Python document worker]
 WORKER -->|verify original| STORE
 WORKER --> DOC[Isolated converter<br/>Docling Parse and Tesseract]
 DOC --> RULES[Category rules and typed validation]
 FACT -.-> AI[LangGraph investigation<br/>review checkpoints]
 AI --> PRIV[Presidio privacy check]
 PRIV -->|Approved redacted text| GROQ[Groq provider adapter]
 GROQ --> VALID[Pydantic validation<br/>source and review checks]
 VALID --> REPORT
 RULES --> FACT[Validated facts + source locators]
 FACT --> DB
 API -.-> TX[Polars normalization]
 FACT -.-> TX
 TX --> MATCH[RapidFuzz candidates]
 MATCH --> REC
 TX --> REC[Python reconciliation]
 REC --> EVID[Evidence Intelligence<br/>NetworkX case traversal]
 EVID --> DB
 EVID --> REPORT[Reports and Insights]
 REPORT --> DB
 API -.-> OBS[OpenTelemetry<br/>metadata only]
 AUTHZ --> CASES[Cases, activity and dashboard]
 AUTHZ --> SETTINGS[Workspaces and members]
 CASES --> DB
 SETTINGS --> DB
```

The diagram shows the intended modular product, not implemented product features. Web owns presentation and uses a typed HTTP boundary. FastAPI authenticates requests, enforces membership, validates data, coordinates processing, and returns verified original attachments. PostgreSQL is the canonical relational store with RLS; Storage is private. Document facts preserve source document and page/row/span locator, extraction version, confidence and review state. AI calls are behind a configurable backend adapter; Pydantic validates results. Reconciliation uses deterministic rules, and reports distinguish verified, claimed, conflicting, and unknown facts.

## Deployment and trust boundaries
Frontend and API can deploy separately. Supabase Auth supplies identity, not workspace authorization. API verifies JWT and membership; database RLS independently constrains rows. Privileged service credentials remain backend-only. Storage policies scope object paths to workspace membership, and API authorization precedes each file transfer.

## Module map
Dashboard aggregates case/report status. Case Management owns investigation lifecycle. Document Intelligence ingests and extracts. Transaction Management normalizes records. Reconciliation compares accepted facts. Evidence Intelligence links provenance. AI Investigation explains gaps and proposes targeted questions. Reports and Insights create traceable outputs. Workspace Settings manages memberships and policy. Do not collapse this into a general chatbot or autonomous agent.


[Rendered diagram](architecture.png) · [Editable source](architecture.mmd)

Next.js loads the verified profile. FastAPI serves the dashboard and enforces workspace access. Dotted API paths mark future modules. The membership endpoint forwards the verified caller token to PostgREST. Storage signing is disabled for clients.


[Specialist decisions](technology-stack.md) · [Document-to-evidence flow](document-processing.md) · [Privacy controls](privacy-and-pii.md)

The [local document pipeline](../document-worker.md) supports explicit processing through FastAPI and a PostgreSQL worker. The browser review interface and downstream specialist modules remain planned. A graph node may request a model call only through the privacy check. Local reconciliation needs no model. NetworkX is a disposable projection of authorized SQL rows. Only validated, human-reviewed outputs may advance to a final report.

## Phase 4 review boundary

The document library batches active job and published version summaries through FastAPI. An authorized review dialog reads immutable versions, resolves the latest corrections and submits revision-checked decisions. In staging and production the coordinator exchanges a live job lease for original bytes over a restricted broker socket. See [implementation and release gates](../document-intelligence.md).


## Local governance

[Phase 5](../reports/phase-5.md) runs Presidio and spaCy after extraction inside the worker. Derived projections and entity candidates are local. The review UI reads protected and restricted projections separately.
