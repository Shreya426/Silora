# Silora Phase 4 · Document intelligence and review

Local implementation report · 19 December 2026. **Hosted rollout is pending.** No production credentials were issued, no hosted migration was run and no customer evidence was used. See the [original audit results](reports/document-intelligence-baseline.md), [foundation](architecture/document-intelligence-foundation.md) and [worker and labelled corpus](document-worker.md) for earlier milestones.

## 4.6 · Integrity

A document, case and workspace bind each job to the original SHA-256. The existing composite foreign keys tie a unique publication to a job and version. The newest published version alone accepts decisions. A locked revision check serializes corrections and version decisions. Reviewers come from the authenticated database session. Raw and normalized machine values remain immutable. Corrections form a separate append-only history. Reprocessing starts a fresh review revision.

Each field retains bounded original text, the extraction method and pipeline identifier, and an actual page or cell reference. Available source details include engine version, normalization rule, normalized page box, table number, source row and column. Input text may already reflect OCR or whitespace processing. CSV records have no physical page. Existing span locators can be displayed, but the engines do not generate character offsets. Missing labels have no invented location. Engine versions for historical records may be unavailable. The worker validates page range, method, category and unique occurrence. PostgreSQL checks published facts against the page map within the publication transaction. These structural checks cannot prove that a compromised parser transcribed the correct characters.

Within-document checks use calendar dates and exact decimals. Money allows two fractional digits and quantities six. GSTIN checking covers format only. Currency prefixes are compared with declared currency on scalar amounts. Rules check invoice date order, local tax split, incompatible tax modes, totals with explicit taxes, subtotal versus available complete lines, and quantity times rate. Statement checks compare explicit debit and credit values and adjacent balances on nondecreasing dates. Missing amounts are never treated as zero. Adjustments, discounts, partial tables and nonstandard statement layouts need human inspection. No reconciliation, fraud scoring, AI calls or financial conclusions are included.

The UI distinguishes valid normalized values, invalid checks, missing required fields, unavailable values, uncertain duplicates and conflicting candidates. Valid means the implemented checks passed. An unavailable score carries its reason, independently of validation. Uncalibrated rules produce no probability. Correcting a value does not rewrite or rerun the machine findings.

## 4.7 · User workflow and API

Log in, open the active workspace and a writable case, upload a supported original, then choose **Process document**. Processing is explicit. Pending and processing states refresh only for visible active work, starting at five seconds and backing off to 30 seconds. The hook supports an interval override and aborts on unmount. Refresh manually after a network error. The requester or a manager can cancel eligible work. Open Processing history for attempts. A failed rerun leaves the prior result available.

Open **Review** from the case or Documents. The modal uses the authorized download route with a temporary browser blob URL revoked on close. It shows the original beside the machine values, source references and review history. Page links use the built-in PDF viewer, whose navigation support depends on the browser. Image previews are single-page. CSV preview is text limited to 100,000 bytes. Download remains available if preview fails. DOCX and XLSX remain storage only.

Owners, admins and reviewers can correct an eligible original field, confirm or reject the current version. Close and unload warn before discarding an edit. A stale submission must reload the server revision and the reviewer must compare the retained draft before resubmitting. A superseded version is read-only. Browser crashes and expired sessions can still lose drafts. Candidates and absent fields cannot be edited individually. History records the reviewer UUID, timestamp, action and revision. Select earlier versions to compare results.

All endpoints below require a verified bearer token and active workspace membership under `/api/v1/workspaces/{workspace_id}`. Document routes use `/documents/{document_id}` after that prefix.

| Method and suffix | Contract |
| --- | --- |
| POST /document-summaries (workspace) | Array of 1–15 document UUIDs in documents. Returns current job and latest published version separately under caller RLS. |
| POST /process | request_key UUID, contributor required. HTTP 202 returns job_id only. |
| GET /processing-status or /processing-history?page=1 | Latest job or 50 jobs per page. |
| GET /processing-jobs/{job_id}/attempts | Ordered attempts with outcomes and safe failure codes. |
| POST /processing-jobs/{job_id}/cancel | Requester or manager, subject to database state. |
| GET /extractions?page=1 | Latest first, 50 versions per page. |
| GET /extractions/{id}?page=1&history_page=1 | Version, classification, page methods, 100 fields, current corrections and up to 100 events from each review stream per page. Streams are sorted together within each page. |
| POST /reviews | extraction_id, expected_revision, action, optional note. Corrected requires fact_id and a string new_value. Version actions are confirmed or rejected. Returns the committed integer revision. 409 indicates stale state, 422 invalid input. |
| GET /download | Authenticated, integrity-checked original, private and no-store. |

## 4.8 · Deployment gate

1. Check project identity, backups, restore test, role creation privileges and the hosted migration history before requesting approval. Run a linked dry run only against the intended disposable project. Stop on drift. Apply nothing to hosted Supabase without explicit approval.
2. After Phase 3, apply in order `20261220000100_document_intelligence.sql`, `20261220000200_document_worker.sql`, `20261220000300_review_integrity.sql`. The third creates the non-login broker role and adds two trigger checks, a security-invoker projection of latest corrections and a bounded caller-RLS summary RPC. No new tables. Keep silora_private outside exposed schemas. Require PostgreSQL 15+ for invoker views. Validate REST schema cache and grants after deployment.
3. In an approved environment, have an administrator create separate LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS identities for the worker and broker. Grant the worker login only silora_document_worker and the broker login only silora_storage_broker with SET ROLE permission. Use independently rotated passwords and TLS certificate verification for WORKER_DATABASE_URL. Test SET LOCAL ROLE inside a transaction and confirm direct table reads and writes fail. The broker must be able to execute processing_input only among the private job functions. Verify that it cannot assume the worker role. See the [deployment checkpoint](reports/phase-4-readiness.md).
4. Keep the single development environment file. In deployment inject per-process secrets through the secret manager without mounting that file. The coordinator must have no Storage or Groq secret. Set WORKER_STORAGE_SOCKET to a private Unix socket, for example /run/silora/storage.sock. Run the broker separately with the Storage secret and its own database login using `python -m uvicorn app.workers.storage_broker:create_broker --factory --uds /run/silora/storage.sock --no-access-log`. Restrict the socket directory and socket to these two service accounts. Never expose it via TCP. The broker accepts job, lease owner and attempt only, checks current eligibility, reconstructs the key, and serves digest-checked bytes for that live lease. No reusable signed URL is passed to the converter. Run `python -m app.workers.run_processing` separately. Development without the broker still uses privileged Storage in the coordinator.
5. Staging and production require non-root Linux, /usr/bin/bwrap, /usr/bin/prlimit, CONVERTER_PYTHON=/opt/silora-converter/bin/python and TESSERACT_EXECUTABLE=/usr/bin/tesseract. Install the isolated interpreter, native dependencies and English language data in a minimal image. Keep /usr and the converter installation free of secrets and workspace files. Only runtime directories and three engine modules are mounted read-only, plus a per-job writable directory. Namespace isolation requests a disconnected network, drops capabilities and clears the environment. Limits cover CPU time, 2 GiB address space per process, 128 descriptors, file size and core dumps. Configure cgroup memory, CPU and PID ceilings, a quota-backed temporary filesystem, egress policy, and a non-root service account. Test actual denial of network and unrelated file access, resource exhaustion, descendant termination and cleanup on the target kernel. Windows development has no equivalent sandbox.
6. Verify two synthetic workspaces, revoked roles, real Auth, PostgREST and private Storage with no customer data. Check membership changes, queue delay, failures, retries, alerts, backup recovery and privacy retention. Stop intake first on rollback, drain or cancel leased jobs, disable workers and revoke runtime logins. Keep immutable originals and versions intact. Prefer a forward migration for repairs.

## Verification evidence

| Scope | Local result |
| --- | --- |
| Backend | 123 pytest passed with native engines. Ruff and formatting passed for 76 files, strict mypy passed for 63 application files. Both API and converter pip check passed. Existing FastAPI TestClient HTTPX deprecation warning remains. |
| SQL and authorization | 102 checks passed in PGlite with simulated Auth, Storage and TAP helpers. 53 intelligence, 16 worker and 33 tenancy checks. Includes direct correction precision, wrong document and fact, stale and superseded versions, inactive and foreign users, attempt immutability, revocation during processing, rollback of malformed metadata and worker grants. |
| Real local database | PostgreSQL 17.12 replayed the populated migration sequence. Concurrent enqueue deduplicated, SKIP LOCKED allowed separate claims and competing reviewers produced exactly one decision. |
| Native process | Separate Python workers published 19 digital invoice fields and four scanned invoice fields. Original bytes matched before and after correction. Invalid precision returned 422, replayed stale revision returned 409, correction and confirmation reloaded with unchanged machine fields. |
| Category integration | Ten API-to-worker-to-PostgreSQL cases. Confirmed statement, receipt, purchase order, delivery challan, credit note, debit note, payment proof, contract and other (CSV). Rejected a partially extracted invalid invoice. Each reloaded its decision and matched downloaded bytes. |
| Web | 7 Vitest and 9 Edge Playwright tests passed. TypeScript, ESLint, Prettier and Next.js production compilation passed. npm ls --depth=0 completed with two extraneous local optional packages, @emnapi/runtime and @img/sharp-wasm32. No runtime dependencies added to the application manifests. |
| Joined browser journey | Synthetic Google callback, single-workspace selection, existing case, upload mixed.pdf, queue, native parsing and OCR, review, correct INV-225 to INV-225-A, confirm, reprocess and reopen read-only v1 with its correction. The browser run used a worker thread with native subprocesses, real Next.js, FastAPI and PostgreSQL. Identity, workspace listing, case shell, PostgREST transport and Storage were fixtures. Another mobile browser test used mocked results for cancellation, source navigation, conflict retention, confirmation and rejection. |
| Reliability | Tests exercised lease recovery and exhaustion, late publication after cancellation, storage failure, invalid bindings, lost heartbeat, shutdown, database publication failure, safe log output, converter timeout, malformed files, path validation, size limits and temporary cleanup. Windows process termination now falls back to killing the direct child if tree termination leaves it alive. No guarantee of descendant cleanup after a hard host crash. |

### Timing and memory

All figures are synthetic development observations on a Windows workstation. The host was also running checks. These are neither service objectives nor controlled speedup measurements.

| Metric | Digital invoice | Scanned invoice |
| --- | ---: | ---: |
| API upload | 1.421 s | 1.065 s |
| Database enqueue to claim, including cold worker start | 2.959 s | 4.425 s |
| Upload through worker exit, status and verified download | 13.346 s | 16.585 s |
| Coordinator peak working set, excluding children | 68,763,648 bytes | 68,710,400 bytes |
| Separate corpus conversion with interpreter startup | 4.395 s | 5.431 s |
| Recognition within that conversion | Not used | 1.197 s |
| In-process classification, extraction and validation | 5.845 ms | 1.280 ms |

The sequential 17-input corpus produced 12 complete and five partial results. Median conversion was 4.604 s versus 5.438 s in 4.3. Nearest-rank p95 increased to 9.997 s from 8.353 s. The sample maximum is the p95 here. Two concurrent native conversions took 5.448 s wall time with individual durations 4.385 s and 5.440 s. A browser run measured 2.713 s from navigation to the actionable library row against a fixture API on the development server. The joined browser scenario took 54.1 s including two processing runs, sign-in and human actions. The earlier annotated quality scores remain historical. The timing script does not recompute those scores.

### Reproduction

Use the [native and PostgreSQL prerequisites](document-worker.md). Run the following from the repository root in separate clean CMD sessions or clear the switches as shown. The native harness starts and removes its own local cluster. Its test identity must never be deployed.

```cmd
node supabase/tests/replay.mjs
node supabase/tests/concurrency.cjs . --pipeline
set SILORA_ALL_CATEGORIES=1
node supabase/tests/concurrency.cjs . --pipeline
set SILORA_ALL_CATEGORIES=
set SILORA_LOCAL_PIPELINE=1
node supabase/tests/concurrency.cjs . --pipeline
set SILORA_LOCAL_PIPELINE=
services\api\.venv\Scripts\python.exe services\api\tests\benchmark_pipeline.py
```

### Remaining work and technical debt

- No hosted verification. Get approval for the exact three migrations, then verify hosted grants, Auth callbacks, JWT membership, REST serialization and actual private Storage with synthetic data.
- Exercise Linux namespaces, broker transport and socket ACLs, aggregate disk and memory limits, process-tree termination, log redaction and worker restart on the target platform. Broker routing and fail-closed configuration have local tests. Live Linux isolation remains unverified.
- Validate disk exhaustion, abrupt coordinator kill and ambiguous commit acknowledgement under load. Current tests simulate failures and expired leases. Collect whole-process-tree memory and production frontend timings.
- Assess retention, privacy controls and independently labelled noisy, multilingual and complex-table evidence. English OCR and simple tables remain the supported baseline. Verify PDF viewer compatibility across browsers. The mobile test checks the source URL and interaction, not pixel accuracy.
- Audit very long histories, multi-request snapshot consistency and large-field review latency. Field and version history use independent pagination. Server revision checks are authoritative. Workspace-wide lists may show actions that a subsequently locked case rejects. Corrections do not imply a financial conclusion.
- Windows runtime and native integration remain developer checks. Automate the real-database, native engine and Linux isolation gates in release CI before deployment. Reconcile extraneous frontend packages on a clean install.

## Exact final-batch manifest

Paths are relative to the Silora repository. Earlier phase changes are listed in the linked milestone reports. Generated caches and temporary test clusters are excluded.

### Created (16)

- `apps/web/src/features/documents/extraction-panel.tsx`
- `apps/web/src/features/documents/extraction-review.tsx`
- `apps/web/src/features/documents/intelligence.test.ts`
- `apps/web/src/features/documents/intelligence.ts`
- `apps/web/src/features/documents/processing-controls.tsx`
- `apps/web/src/features/documents/review.css`
- `apps/web/src/features/documents/source-viewer.tsx`
- `apps/web/src/features/documents/use-processing.ts`
- `docs/decisions/ADR-014-converter-isolation.md`
- `docs/document-intelligence.md`
- `services/api/app/api/extraction_review.py`
- `services/api/app/services/document_intelligence/integrity.py`
- `services/api/app/services/document_intelligence/review.py`
- `services/api/app/workers/storage_broker.py`
- `services/api/tests/benchmark_pipeline.py`
- `supabase/migrations/20261220000300_review_integrity.sql`

### Modified (36)

- `README.md`
- `apps/web/e2e/auth.spec.ts`
- `apps/web/src/features/cases/detail.tsx`
- `apps/web/src/features/documents/library.tsx`
- `apps/web/src/lib/api/client.ts`
- `docs/architecture/architecture.mmd`
- `docs/architecture/architecture.png`
- `docs/architecture/data-model.md`
- `docs/architecture/document-processing.md`
- `docs/architecture/security.md`
- `docs/architecture/system-design.md`
- `docs/document-worker.md`
- `services/api/app/api/documents.py`
- `services/api/app/config.py`
- `services/api/app/integrations/document_engines/contracts.py`
- `services/api/app/integrations/document_engines/converter_entrypoint.py`
- `services/api/app/integrations/document_engines/document_converter.py`
- `services/api/app/main.py`
- `services/api/app/repositories/document_intelligence/document_extraction_repository.py`
- `services/api/app/repositories/document_intelligence/document_extraction_review_repository.py`
- `services/api/app/repositories/document_intelligence/document_processing_repository.py`
- `services/api/app/repositories/document_intelligence/worker_repository.py`
- `services/api/app/schemas/document_intelligence/extraction.py`
- `services/api/app/schemas/document_intelligence/jobs.py`
- `services/api/app/schemas/document_intelligence/processing.py`
- `services/api/app/schemas/document_intelligence/provenance.py`
- `services/api/app/services/document_intelligence/extraction.py`
- `services/api/app/services/document_intelligence/validation.py`
- `services/api/app/workers/document_processing_worker.py`
- `services/api/app/workers/run_processing.py`
- `services/api/tests/fixtures/document_intelligence/README.md`
- `services/api/tests/local_pipeline.py`
- `services/api/tests/test_document_extraction.py`
- `services/api/tests/test_processing_worker.py`
- `supabase/tests/concurrency.cjs`
- `supabase/tests/database/document_intelligence.test.sql`
