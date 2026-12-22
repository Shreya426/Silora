# System design

## Running components

```mermaid
flowchart LR
  Web["Next.js web app"] -->|Sign in| Auth["Supabase Auth"]
  Web -->|Bearer token| API["FastAPI routes and authorization"]
  API -->|Verify signing keys| Auth
  API --> Domain["Case, reconciliation and investigation services"]
  Domain --> Repo["Repositories"]
  Repo --> DB[("PostgreSQL with RLS")]
  API -->|Authorized file operations| Storage["Private Supabase Storage"]
  Worker["Document worker"] -->|Claim jobs and publish results| DB
  Worker -->|Lease and private socket| Broker["Storage broker"]
  Broker -->|Verify lease| DB
  Broker -->|Read original| Storage
  Worker -->|Isolated process| Converter["Document conversion and OCR"]
```

The web app initiates OAuth and exchanges the callback code on the server. The API verifies the caller and resolves workspace membership. Repositories pass caller credentials for user-scoped reads. Privileged operations have separate authorization checks. Worker and broker database roles are distinct.

The worker claims a processing lease. In staging and production, the broker verifies that lease before retrieving the original over its private Storage connection. The worker passes the file to an isolated converter, validates the results and publishes versioned evidence. The converter receives no provider credentials.

Confirmed allocations drive reconciliation. Evidence links support investigation and reporting. The [investigation workflow](../decisions/ADR-012-investigation-inference.md) runs locally over case data.

## Deployment and trust boundaries
Frontend and API can deploy separately. Supabase Auth supplies identity, not workspace authorization. API verifies JWT and membership; database RLS independently constrains rows. Privileged service credentials remain backend-only. Storage policies scope object paths to workspace membership, and API authorization precedes each file transfer.

## Module map
Dashboard aggregates case/report status. Case Management owns investigation lifecycle. Document Intelligence ingests and extracts. Transaction Management normalizes records. Reconciliation compares accepted facts. Evidence Intelligence links provenance. AI Investigation explains gaps and proposes targeted questions. Reports and Insights create traceable outputs. Workspace Settings manages memberships and policy. Do not collapse this into a general chatbot or autonomous agent.


## Historical design

[Original architecture rendering](architecture.png) · [Editable Mermaid source](architecture.mmd)

This earlier design explored a provider path, direct worker access to Storage and additional tooling. Those connections are historical design options. Use the runtime diagram above for the deployed process boundaries and [Railway prerequisites](../railway.md) for service configuration.

[Specialist decisions](technology-stack.md) · [Document-to-evidence flow](document-processing.md) · [Privacy controls](privacy-and-pii.md)

The [local document pipeline](../document-worker.md) supports explicit processing through FastAPI and a PostgreSQL worker. The browser review interface supports corrections and confirmation. Case investigations use local evidence and validated claims. Local reconciliation needs no model. NetworkX is a disposable projection of authorized SQL rows. Only validated, human-reviewed outputs may advance to a final report.

## Phase 4 review boundary

The document library batches active job and published version summaries through FastAPI. An authorized review dialog reads immutable versions, resolves the latest corrections and submits revision-checked decisions. In staging and production the coordinator exchanges a live job lease for original bytes over a restricted broker socket. See [implementation and release gates](../document-intelligence.md).


## Local governance

[Phase 5](../reports/phase-5.md) runs Presidio and spaCy after extraction inside the worker. Derived projections and entity candidates are local. The review UI reads protected and restricted projections separately.
