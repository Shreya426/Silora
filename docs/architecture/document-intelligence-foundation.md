# Phase 4.2 · Database foundation and processing contracts

Historical schema checkpoint. The worker and review interface described as pending at this point are now implemented. See [current boundaries](system-design.md).

Local implementation only. The migration has not been applied to hosted Supabase. The upload path, original files, API routes and frontend functionality are unchanged. This milestone defines database operations and typed contracts. There is no running consumer, parser, model call or extraction endpoint.

## Data model and access

The migration follows the five existing migrations. It creates five RLS-enabled relations. All use workspace, case and document scope with composite foreign keys. The two existing relations gain nullable links so legacy rows remain valid.

| Relation | Purpose and invariants |
| --- | --- |
| document_processing_jobs | Requester, request key, pipeline version and original SHA-256 snapshot. One active job per workspace/document/pipeline. Due, expiry and history indexes support bounded lookups. A job restricts deletion of its original. |
| document_processing_attempts | One attempt per generation. Only one open attempt per job. Completion records outcome and timing. Closed attempts are immutable. |
| document_extractions | One publication per job and monotonic version per document. The schema version, missing paths and validation issues belong to this version. Only the review revision can advance. |
| document_classifications | One machine decision per extraction. A known decision has a category. Unknown and ambiguous decisions have no forced category. Indicators are bounded in the typed contract. |
| extracted_facts | Existing machine values, normalized values and locators. Versioned fields use a path and optional zero-based row index to preserve item relationships. A missing confidence score requires an explicit reason. Legacy facts retain their original score requirement. |
| review_history | Existing fact decisions. New rows reference the document, extraction and fact together. Reviewer and prior value come from the database. Direct authenticated inserts remain possible only for authorized legacy fact reviews. |
| document_extraction_reviews | Whole-version confirmation or rejection. The same revision counter orders field corrections and whole-version decisions. |

Caller repositories use the existing PostgREST connection and verified user session. The authenticated role has scoped SELECT access. Lease and worker identities are excluded from the permitted projections. No direct authenticated writes to the five new tables. No worker login, service-key distribution or hosted grant provisioning is included.

- **Enqueue** uses enqueue_document. An active owner, admin or member may enqueue a nondeleted document on an eligible case. Replaying its request key returns the existing job. Reusing the key with another pipeline or submitting a second active request for that pipeline conflicts. A deliberate new run requires a fresh key.
- **Cancel** uses cancel_document_processing. An active requester or workspace owner/admin may terminate pending or processing work. Terminal states cannot be reopened.
- **Review** uses review_document_extraction. The owner, admin or reviewer supplies a document, extraction and expected revision. The RPC locks the document and latest extraction, checks case eligibility and serializes updates. A stale revision or superseded version raises PT409. A correction must have the same JSON scalar type as its prior value. Category-specific semantic checks still belong at the future trusted validation boundary. A correction invalidates an earlier confirmation because only a confirmation at the current revision applies. Never derive current approval from the legacy review_status column.

## Lifecycle and contracts

Pending → processing → completed, partially_completed, failed or cancelled. Pending can also cancel directly. Recoverable errors or lease expiry return processing to pending within budget. The default of three attempts includes the initial claim. An exhausted job fails. Terminal states preserve all prior attempts.

The private claim_document_job function uses FOR UPDATE SKIP LOCKED and increments the generation. renew_document_lease, record_processing_error and publish_document_extraction require a matching owner, generation and live lease. recover_document_job operates on expired processing rows. A future worker must use narrow execution grants, keep transaction boundaries short and recheck authorization before reading the private original. Never grant arbitrary DML to a worker. Per-tenant quotas, supported pipeline allowlists, polling, cleanup of ineligible queued work and retry scheduling are deployment concerns before enabling execution.

Publication locks the job and document, checks requester membership, case eligibility and the stored digest, allocates the next version, inserts the classification and fields and finishes the job in one transaction. Storage bytes are not read by SQL. A future coordinator must independently check the original bytes. Typed payloads retain raw text and optional normalized values. Send decimal and date values as exact strings. Page, row, column and paragraph numbers are one-based. Page boxes are normalized and text spans use start and end offsets. A typed field's source document and version come from its parent. A partial publication can report an ambiguous classification and missing fields without inventing machine values.

The category contracts cover invoices, bank statements, purchase orders, delivery challans, receipts, payment proofs, credit notes, debit notes, contracts and other documents. Validation is structural. Mapping parsed source content into these contracts and checking a locator against an actual original remains future work.

## Reproduction from the repository root

```powershell
node supabase/tests/replay.mjs
Push-Location services/api
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m mypy app
.\.venv\Scripts\python.exe -m ruff check app tests
.\.venv\Scripts\python.exe -m ruff format --check app tests
Pop-Location
```

The replay runs migrations from empty and discovers each database test. PGlite executes PostgreSQL statements with a synthetic Auth/Storage schema and small substitutes for TAP assertions. The Python repository tests use HTTPX MockTransport. Neither test proves hosted PostgREST behavior.

For the optional two-session Windows x64 test, install tools in a separate temporary folder. The runner initializes a random password and loopback port, applies the five historical migrations, inserts synthetic legacy data, upgrades, checks simultaneous submissions, tests claiming while the first transaction remains locked and verifies that the second reviewer waits and receives a revision conflict. It shuts down its own cluster and removes its temporary data directory.

```powershell
$tools = Join-Path $env:TEMP ("silora-verify-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $tools | Out-Null
npm.cmd install --prefix $tools --ignore-scripts --no-save --no-audit --no-fund @embedded-postgres/windows-x64@17.12.0-beta.19 pg@8.23.1
node supabase/tests/concurrency.cjs $tools
```

The native test uses real PostgreSQL locks with simulated Supabase identities. No app dependencies or secrets are required for the database tests. Hosted REST, real JWTs, Storage, provider-specific default grants and native pgTAP remain separate release checks.

## Rollout and reversibility

Before any approved hosted deployment, audit current grants and policies, inspect legacy facts and reviews, take a verified backup, replay on a disposable project and review the dry run. Keep silora_private unexposed. Test direct REST access with independent identities and verify error mapping. No hosted writes are authorized by this document.

The migration does not delete or rewrite historical rows. The replacement provenance constraint uses NOT VALID to preserve historical rows while checking new writes. Validate old data separately. If unused, reverse in a reviewed migration by removing the new RPCs, triggers and dependencies, restoring the legacy append_review policy and provenance_required constraint, then dropping only empty extensions and tables in reverse dependency order. After first use, dropping the versions, jobs or review links would irreversibly erase evidence history. Disable ingress and repair forward. No automatic destructive down migration is supplied.

## Exact change manifest

Created files, relative to the repository root

```text
supabase/migrations/20261220000100_document_intelligence.sql
supabase/tests/database/document_intelligence.test.sql
supabase/tests/local-bootstrap.sql
supabase/tests/concurrency.cjs
services/api/app/schemas/document_intelligence/__init__.py
services/api/app/schemas/document_intelligence/jobs.py
services/api/app/schemas/document_intelligence/classification.py
services/api/app/schemas/document_intelligence/extraction.py
services/api/app/schemas/document_intelligence/payloads.py
services/api/app/schemas/document_intelligence/provenance.py
services/api/app/schemas/document_intelligence/review.py
services/api/app/repositories/document_intelligence/__init__.py
services/api/app/repositories/document_intelligence/document_processing_repository.py
services/api/app/repositories/document_intelligence/document_classification_repository.py
services/api/app/repositories/document_intelligence/document_extraction_repository.py
services/api/app/repositories/document_intelligence/document_extraction_review_repository.py
services/api/tests/test_document_intelligence.py
docs/architecture/document-intelligence-foundation.md
```

Modified files

```text
supabase/tests/replay.mjs
services/api/app/repositories/postgrest.py
apps/web/e2e/auth.spec.ts
docs/architecture/data-model.md
docs/architecture/security.md
docs/decisions/ADR-009-jobs.md
```

The browser test scopes the original registration status assertion to the main area to exclude the development server's rendering indicator. The PostgREST wrapper supplies a specific 409 message for enqueue and review conflicts.
