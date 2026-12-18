# System design

```mermaid
flowchart LR
 U[User] --> WEB[Next.js App Router<br/>Dashboard and product modules]
 WEB -->|Supabase SSR session| AUTH[Supabase Auth]
 WEB -->|bearer JWT| API[FastAPI API<br/>auth, validation, orchestration]
 API --> AUTHZ[JWT verification + workspace membership]
 AUTHZ --> DB[(Supabase PostgreSQL<br/>RLS + provenance)]
 API --> STORE[Private Supabase Storage]
 API --> DOC[Document Intelligence<br/>classification and extraction]
 DOC --> AI[AI orchestration<br/>bounded investigation agents]
 AI --> GROQ[Groq provider adapter]
 DOC --> FACT[Validated facts + source locators]
 FACT --> DB
 API --> TX[Transaction Management]
 TX --> REC[Deterministic Reconciliation]
 REC --> EVID[Evidence Intelligence<br/>support/conflict/missing links]
 EVID --> DB
 EVID --> REPORT[Reports and Insights]
 REPORT --> DB
 WEB --> CASES[Case Management]
 WEB --> SETTINGS[Workspace Settings]
```

The diagram shows the intended modular product, not implemented product features. Web owns presentation and uses a typed HTTP boundary. FastAPI authenticates requests, enforces membership, validates data, coordinates processing, and issues authorized short-lived storage links. PostgreSQL is the canonical relational store with RLS; Storage is private. Document facts preserve source document and page/row/span locator, extraction version, confidence and review state. AI calls are behind a configurable backend adapter; Pydantic validates results. Reconciliation uses deterministic rules, and reports distinguish verified, claimed, conflicting, and unknown facts.

## Deployment and trust boundaries
Frontend and API can deploy separately. Supabase Auth supplies identity, not workspace authorization. API verifies JWT and membership; database RLS independently constrains rows. Privileged service credentials remain backend-only. Storage policies scope object paths to workspace membership, and API authorization precedes signed URL issuance.

## Module map
Dashboard aggregates case/report status. Case Management owns investigation lifecycle. Document Intelligence ingests and extracts. Transaction Management normalizes records. Reconciliation compares accepted facts. Evidence Intelligence links provenance. AI Investigation explains gaps and proposes targeted questions. Reports and Insights create traceable outputs. Workspace Settings manages memberships and policy. Do not collapse this into a general chatbot or autonomous agent.
