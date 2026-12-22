# Phase 4.1 · Document intelligence audit and delivery plan

19 December 2026 · Review draft · No implementation or deployment authorized by this document

## Decision for review

Keep the Phase 3 upload transaction and original download contract intact. A contributor explicitly queues a document. A separate Python worker claims a durable PostgreSQL job, checks authorization and integrity again, runs an isolated converter and publishes one immutable version. Reviewers compare fields with the original and append decisions. A failed rerun leaves the last successful version available.

Use the existing extracted_facts and review_history as the field and correction records. Add job, attempt, classification, extraction and whole-version decision records. This avoids two competing histories. The main migration risk is the existing permission to insert reviews directly. Address it before enabling review writes.

**Boundary.** No provider calls, Groq inference, PII processing, entity matching, reconciliation, financial conclusions, graph work or reports. Parsing a date or decimal into a typed value is in scope. Determining whether two records represent the same payment is deferred. The root configuration stays shared. The converter receives neither environment secrets nor user tokens.

## Audit evidence and reuse

Paths below are repository relative. A = services/api/app, W = apps/web/src, T = services/api/tests. Names in braces expand to individual files.

| Area | Observed implementation | Consequence |
| --- | --- | --- |
| Upload | A/api/documents.py and A/services/documents.py use Contributor, an active case, a 25,000,000-byte cap, SHA-256 and duplicate detection. A/services/file_validation.py covers PDF, DOCX, XLSX, CSV, JPEG and PNG. | Keep upload independent of worker availability. Upload acceptance alone does not establish safe conversion or usable text. |
| Storage | A/services/storage.py constructs bound keys and checks downloaded bytes. A/repositories/documents.py scopes reads by workspace and nondeleted rows. A/schemas/evidence.py excludes storage paths. | Reuse object_path, validation and digest checks. The current download returns an attachment, so page navigation needs a separate authorized presentation path. |
| Access | A/main.py registers routers under the configured prefix. A/api/workspaces.py supplies Access, Contributor and Admin. A/auth.py verifies identity and membership. A/repositories/postgrest.py uses caller credentials and Decimal. A/services/request_limits.py bounds requests per process. | Keep thin routers and caller RLS. No nested api/v1 directory. Per-process HTTP limits cannot bound worker concurrency or tenant backlog. |
| Database | 0001_initial.sql defines document status and field provenance. 20261218000100_tenant_security.sql adds same-case FKs, role checks and review_history. 20261218000200_private_storage.sql and 20261219000100_artifact_scope.sql protect private objects. 20261219000200_investigation_workspace.sql binds uploads, adds activity and content uniqueness. | Keep all five migrations unchanged. documents.status lacks partial and cancelled states. document_type is a user label. Neither should become machine output. |
| Web | W/features/documents/{upload,library}.tsx serve case and workspace views. W/features/cases/detail.tsx includes the library. W/lib/api/{client,use-resource,contracts}.ts and W/features/workspace/context.tsx handle session transport, cancellation and workspace selection. | Add one review route inside the protected layout. Reuse existing library and download controls. Avoid polling each list row. |
| Runtime | Python 3.12.10 in services/api/.venv. Docling was absent. pytesseract was importable but tesseract was unavailable on PATH. services/api/pyproject.toml already pins several document libraries. No durable worker or broker found. | Follow ADR-007 and ADR-009. Keep engine imports out of API startup. Verify isolated dependencies and executable discovery before promising OCR. |
| Verification | T/conftest.py disables developer settings. T/test_investigations.py, supabase/tests/database/tenant.test.sql, apps/web/e2e/auth.spec.ts and scripts/verify_hosted.py cover different layers. supabase/tests/replay.mjs currently loads only tenant.test.sql. | Extend test discovery explicitly. Simulated Storage, Auth and SQL replay cannot establish real worker permissions, locking or OCR fidelity. |

## 4.2 · Persistence and contracts

Create supabase/migrations/20261220000100_document_intelligence.sql after checking timestamp ordering, plus A/schemas/document_intelligence/{jobs,classification,extraction,review,provenance}.py and A/repositories/document_intelligence/{processing_repository,extraction_repository}.py. Modify docs/architecture/{data-model,security}.md and docs/decisions/ADR-009-jobs.md. Add supabase/tests/database/document_intelligence.test.sql and update supabase/tests/replay.mjs.

| Relation | Proposed design |
| --- | --- |
| document_processing_jobs | Tenant, case, document, requester, original digest, pipeline fingerprint, request key, state, attempt budget, next eligible time, lease generation and expiry, safe error code, cancellation and lifecycle timestamps. Unique request key within document scope, partial unique active index per document and fingerprint. Index due work and expired leases separately. |
| document_processing_attempts | Append attempt number, correlation ID, timing, engine versions, outcome, OCR use and safe error class. Unique job and attempt. Restrict lease data to the worker. |
| document_extractions | Immutable version number per document, unique job, source digest, schema and engine versions, completeness, missing fields and warnings. Allocate under a document lock. A failed attempt publishes nothing. |
| document_classifications | One per extraction with category, known/ambiguous/unknown state, optional calibrated confidence and bounded indicator references. Preserve the upload label separately. |
| extracted_facts | Add nullable extraction FK for legacy rows, field path, group/row identity and confidence availability. Unique field occurrence per extraction. Reuse raw_value, normalized_value, source_locator, method and extractor_version. Keep transaction_id empty. |
| review_history | Retain existing rows. Append typed corrections, reviewer, reason and revision per fact. Derive effective values from ordered history. Preserve the original field even after rejection. |
| document_extraction_reviews | Append whole-version confirm/reject decisions with reviewer, timestamp, reason and reviewed revision. Invalidate current confirmation when a later correction occurs. A new extraction starts unreviewed. |

**Constraint conflict.** provenance_required is NOT VALID but still enforces non-null confidence on new rows. Replace it transactionally with a scoped check preserving nonempty locators, method and version, existing score bounds and the legacy rule. New fields may have null confidence only with an explicit unavailable reason. Never assign zero or a made-up score. Audit old rows before validating constraints. Represent missing expected fields on the extraction, without fabricating facts or source references.

Use composite workspace/case/document FKs to documents and scoped unique parent keys through jobs, versions and fields. Reviews inherit scope through their fact or extraction. Index version history, field lookup and ordered reviews. Keep flexible layout data in bounded JSONB. Store raw and typed values separately, using exact decimal strings or numeric for money. Preserve currencies independently.

**Access policy.** Enable RLS and revoke default grants before exposing any relation. Active members read their own workspace results. Owner/admin/member enqueue against eligible cases. Requester or owner/admin may cancel. Owner/admin/reviewer review. Resolved or archived cases retain read access and block mutations. Reject wrong case, inactive membership, removed originals and stale versions. Use auth.uid() for actor attribution. Test REST calls outside FastAPI. Restrict the existing append_review policy to legacy facts and route new reviews through a transactional RPC that checks role, field scope, permitted type, revision and current case state. Preserve legacy review tests. Use fixed search paths, qualified relations and explicit execute grants for privileged functions.

**Gate.** Replay from empty and populated Phase 3 snapshots. Verify permissions, unknown confidence, same-tenant case substitution, immutable history, duplicate submissions and rollback of failed writes. Run real PostgreSQL concurrency tests before deployment. Review grants and dry-run the migration on a disposable project. No hosted writes in 4.1. If deployment fails, disable enqueue and workers, retain completed history and repair forward.

## 4.3 · Evaluation set and engine adapters

First create T/fixtures/document_intelligence/{README.md,manifest.json,ground_truth.json}, scripts/evaluate_extraction.py and T/test_document_engines.py. Use synthetic documents only. Have a person independently check expected categories, values, omissions, page regions, row order and cell relationships against each original. Record file hashes and separate development and held-out examples by template. Include every category, clean and degraded scans, rotation, mixed scanned/text PDFs, Indian number grouping, ambiguous dates, multiple pages, repeated headers, merged cells, missing fields, unknown documents and malformed inputs. Do not use parser output as truth.

Create A/integrations/document_engines/{contracts,docling_adapter,tesseract_adapter,converter_entrypoint}.py, the converter dependency group in services/api/pyproject.toml. Update A/config.py, .env.example, docs/decisions/ADR-007-documents.md and docs/architecture/document-processing.md. Keep worker settings optional for API-only startup. Configure converter executable, model directory, language allowlist and resource budgets centrally. Do not create a second .env.

- In a disposable Python 3.12 environment resolve one Docling distribution with only needed format and local inference dependencies. Start from the repository specialist matrix, verify available extras, record dependency and model licenses, pin resolved wheels, assets, language packs and hashes. No new broker, OCR wrapper or competing PDF parser. Audit existing library consumers before any dependency removal.
- The Tesseract adapter configures the CLI within Docling. Preflight binary, language data and offline weights. Use native text on digital pages and OCR only where needed. Test mixed pages for duplicated text. Disable remote services, embedded link fetching and unapproved model downloads. Run conversion with no secrets, network access or shared customer directory. Bound bytes, pages, pixels, expanded archive size, time, CPU, memory, output and temporary disk. Terminate the process tree and clean temporary files on every outcome.
- Return ordered blocks, headings, tables, page dimensions, coordinates and cell spans through a versioned contract. Preserve original page numbering and transformation metadata. For Word retain paragraph/table identifiers, for spreadsheets sheet and cell, for CSV physical row and column. If a format loses provenance, record a fixture and withhold unsupported fields. Permit a narrow fallback only after review. Verify CSV separately against Docling before introducing any alternative.

**Gate.** Demonstrate offline parsing of clean and scanned samples, mixed-page routing, page and cell fidelity, bounded failure on malformed files and explicit missing-engine diagnostics. Do not claim all uploaded formats work based on extension alone.

## 4.4 · Durable execution and API

Create A/api/document_processing.py, A/services/document_intelligence/{ingestion_service,processing_service}.py, A/workers/{document_processing_worker,job_leases,worker_health}.py and T/{test_processing_api,test_processing_worker}.py. Register the router in A/main.py. Update package.json and docs/development.md with a separate worker command. Reuse the API environment for the coordinator and invoke the isolated converter via a bounded local interface. Keep enqueue disabled until publication is proven.

1. Validate caller, document, case and current digest. An invoker RPC creates or returns a job atomically. Lock the target while resolving duplicates. A replay returns the same job, including after completion. Explicit reprocessing with a new request key creates a new version only if no equivalent job is active. Bound active work per tenant.
2. Claim due rows with FOR UPDATE SKIP LOCKED in a short transaction. Increment a generation token, set a lease and heartbeat. Do not hold a connection or row lock through conversion. Use a dedicated worker identity limited to claim, renew, fetch authorized input, finish and fail operations. No saved end-user JWT. Restrict access to the exact leased object through a trusted backend transport. Never pass privileged Storage credentials to the parser. Prove the worker grants and object scoping on a disposable project before enabling it.
3. Recheck requester membership, case eligibility, digest, bound key, size and format before access and again before publication. Reject stale generation tokens. If a user loses access, the case closes or cancellation wins, discard output. Make publication and cancellation serialize on the job row.
4. States are pending → processing → completed, partially_completed, failed or cancelled. Pending can cancel directly. Transient failures return to pending with bounded exponential backoff and jitter. Exhausted retries end failed. Expired leases are reclaimable within the attempt budget. Integrity failures, unsupported formats and unsafe input require action. A missing engine marks the worker unready. Never report completion from an empty converter response.
5. Emit structured events keyed by job, attempt, correlation ID and document UUID. Expose queue age, worker heartbeat, durations, retries, extraction and OCR failures with low-cardinality labels. Keep filenames, text, field values, tokens, object paths and provider errors out of logs. Show safe error codes and next actions.

**Proposed HTTP contract** under /api/v1/workspaces/{workspace_id}/documents/{document_id}. Carry request keys and expected revisions in validated JSON to reuse current CORS settings.

| Method and suffix | Behavior |
| --- | --- |
| POST /process | 202 with job identity and state, return existing work on replay |
| GET /processing-status and GET /processing-history | Latest or selected job, safe failure, retry timing and paginated attempts |
| POST /processing-jobs/{job_id}/cancel | Scope-check job and request cancellation |
| GET /classification and GET /extraction | Select immutable version, return original and effective values, indicators, missing fields and review state |
| PATCH /extraction/review | Append a field decision or correction against the specified revision |
| POST /extraction/confirm and POST /extraction/reject | Decide the exact reviewed version, reject stale revisions with 409 |
| GET /extraction/source | Resolve authorized version and locator into a bounded preview or structured source excerpt |

Return 401 for invalid sessions, 403 for denied roles, 404 for inaccessible scoped records, 409 for conflicting state, 422 for invalid inputs and 503 for unavailable dependencies. Avoid leaking whether a foreign document exists. Extend generic PostgREST conflict handling only where a processing-specific explanation is needed.

**Gate.** Two workers racing a duplicate request publish at most one result. Kill a worker mid-job, reclaim its lease and prove stale results cannot commit. Test cancelled, revoked, archived and tampered inputs. Verify API latency is independent of parsing time.

## 4.5 and 4.6 · Structured extraction and provenance

Create A/services/document_intelligence/{classification_service,extraction_service,validation_service,provenance_service}.py and A/schemas/document_intelligence/{invoice,receipt,bank_statement,purchase_order,delivery_challan,credit_note,debit_note,payment_proof,contract,other}.py. Add T/{test_document_classification,test_structured_extraction,test_extraction_provenance,test_extraction_review}.py. Extend the repositories and API introduced earlier.

| Schema | Initial fields or groups |
| --- | --- |
| Invoice | Number, issue/due dates, seller, buyer, GSTIN, subtotal, CGST, SGST, IGST, currency, total, product/quantity/rate/amount rows |
| Bank statement | Holder, bank, period and ordered transaction date, description, reference, debit, credit and balance rows |
| Receipt and payment proof | Separate receipt number and payment reference schemas, payer, recipient, date, amount, currency and payment channel |
| Purchase order and delivery challan | Separate order and dispatch identifiers, dates, parties, linked references and ordered product/quantity rows. Preserve quoted rates where present. |
| Credit note and debit note | Separate note types, dates, original invoice reference, issuer, recipient, reason, tax and amount |
| Contract and other | Parties, effective dates and explicit terms for contracts. Unknown content retains indicators without forced business fields. |

Use deterministic heading, label and table evidence. Require supporting source references. Treat user labels as hints. Keep conflicting signals ambiguous. Distinguish monetary zero from missing, validate date ambiguity, currency, Indian grouping, GSTIN format and exact decimals. Preserve original strings and mark unresolved candidates for review. Never infer a balancing amount or pair transactions.

Publish the header, classification, validated fields, source map, timeline event and terminal job update in one fenced transaction. Roll back on failure. Persist minimal source blocks needed for review under the same RLS. Record document hash, pipeline fingerprint, schema version, parser or OCR method, field path, page/row/span, geometry where available, field confidence and reason when unknown. Check every locator against its version and source block before saving. Reprocessing never moves prior corrections automatically.

**Gate.** Report classification confusion including abstentions, exact field precision/recall, monetary and date accuracy, line-item grouping and cell accuracy, locator accuracy, missing-field hallucinations, failure rate and median/p95 latency by format and scan quality. Publish sample counts, hardware and failure examples. Agree thresholds using the measured development baseline before scoring held-out templates. Block release for invented values, wrong-document references or mutable history.

## 4.7 · Protected review experience

Create W/app/(workspace)/documents/[documentId]/page.tsx, W/features/documents/{processing-controls,extraction-review,source-preview,field-review,version-history}.tsx, W/lib/api/document-intelligence.ts, W/features/documents/field-review.test.ts and apps/web/e2e/document-intelligence.spec.ts. Modify W/features/documents/library.tsx, W/features/cases/detail.tsx and W/components/layout/shell.tsx for entry points, accurate evidence copy and breadcrumbs. Extend W/lib/api/client.ts only for shared authenticated preview transport if necessary. Keep upload.tsx independent.

Show original upload category beside detected type. Present source and fields together on desktop and switchable panes on mobile. Selecting a field opens the exact page/region or sheet/row. Use authorized raster previews for PDF/image sources, generated in isolation with the approved renderer, and escaped structural excerpts for other formats. Keep previews private, bounded and uncached. No inline execution of uploaded files. Clear previews on workspace change and logout.

Offer explicit Process, retry, cancel, version selection, correct, confirm and reject actions subject to permissions. Show pending, partial, ambiguous, missing, unavailable confidence, offline and stale-edit states. Poll only visible active work with backoff, abort on navigation and stop on terminal states. Keep earlier results visible during reruns. Never show a correction as saved before the server returns its revision.

**Gate.** Test keyboard and mobile navigation, source selection, two reviewers racing, interrupted requests, session expiry, denied deep links and persistence after reload. Verify a correction changes the effective value while the machine value and downloaded bytes stay unchanged.

## 4.8 · Integration and release

Extend scripts/verify_hosted.py and apps/web/scripts/hosted-journeys.mjs for explicitly selected disposable projects. Add T/test_document_pipeline.py, docs/document-intelligence.md and .github/workflows/document-intelligence.yml. Update README.md and docs/architecture/{system-design.md,architecture.mmd,architecture.png} when the implemented topology changes. Keep routine CI credential-free. Run native engines with pinned local assets in a separate integration job and real database contention tests against PostgreSQL.

| Release check | Required evidence |
| --- | --- |
| Regression | Existing upload, duplicate handling, download, archive, workspace switch, dashboard and auth suites pass with the worker stopped and running. |
| End to end | Upload a digital invoice and a scanned statement, queue, observe transitions, inspect source locations, correct, reload, confirm, rerun and retrieve both versions. Compare original hashes. |
| Isolation | Independent users across two workspaces, mismatched case/document IDs, inactive and revoked roles, direct REST writes, private previews and attempted worker RPC calls from a user session. No leaked bytes or fields. |
| Recovery | Concurrent requests, crash, lost acknowledgement after commit, stale lease, network outage, timeouts, full temporary disk, malformed and oversized input, cancellation and restart. No duplicate publication. |
| Operations | Review migration diff, scoped grants, backup, dry run and cleanup. Verify health, queue age, safe logs, resource peaks and evaluation results. Disable new jobs first during rollback. Preserve originals and history. |

## Baseline and review gate

During 4.1 the local regression run passed 33 pytest tests, 33 SQL replay checks and six Vitest tests. Ruff, mypy, TypeScript and ESLint passed. The FastAPI TestClient emitted its existing HTTPX deprecation warning. The replay substitutes Auth and Storage helpers. Browser, hosted, native OCR, concurrency and extraction-quality tests were not run for this audit. No Phase 4 behavior exists yet.

Approve 4.2 separately. The first implementation should cover only an additive migration, scoped contracts, repositories and tests. Before shipping the worker, validate the restricted identity and private-object transport. Before shipping extraction, approve the labelled corpus and measured quality criteria. No hosted migration is implied by this plan.
