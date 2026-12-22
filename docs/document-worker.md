# Silora · Document intelligence 4.3–4.5

Local implementation and evaluation, 19 December 2026. No hosted migration or real customer-data processing. [Architecture](architecture/system-design.md) · [SQL foundation](architecture/document-intelligence-foundation.md) · [Corpus definitions](../services/api/tests/fixtures/document_intelligence/README.md) · [Measured results](../services/api/tests/fixtures/document_intelligence/evaluation.json)

## Implemented boundaries

The existing upload request saves the authorized original and metadata. Explicit processing creates a PostgreSQL job through the caller's Phase 4.2 repository. A dedicated Python process claims work, checks authorization, validates the bound object path, downloads using the existing private Storage service and checks digest and size. The SQL publication function rechecks the lease, document, case and current membership. A successful transaction records classification, field provenance, extraction version, warnings, page methods and final job state together.

Three gaps from the 4.1 plan informed the changes. The 4.2 private functions had no execution identity, publication did not store page counts or classification method, and the receipt schema omitted method and reference. The additive migration creates a NOLOGIN role and scoped wrapper functions plus extraction_processing_metadata. Receipt now accepts both optional fields. The previous migrations stay unmodified.

### 4.3 · Conversion

The isolated interpreter imports Docling Parse 7.29.1 and Docling Core 2.110.0 for native PDF lines, page geometry and ordered source blocks. This path uses the Docling PDF backend without downloading layout-model weights. It groups aligned text cells and explicitly separated columns. PDFium 5.15.2 renders scan pages for OCR only. Pillow 13.0.0 handles images. CSV uses Python's bounded CSV reader to retain row and column references. No second PDF text parser or LLM participates. Native Tesseract 5.5.3.20260724 was run locally with English data. The native executable and language files are separate from any Python wrapper. The development environment also evaluated docling-slim 2.159.1. The converter manifest includes only the necessary backend, geometry, rendering and image packages.

Pages with no usable native blocks or sparse text over a bitmap go to OCR. The adapter compares orientation candidates using Tesseract word scores and maps selected boxes back to the original page. It returns separate unavailable, language, no-text and OCR failure codes. A blank scan can fail the job. Sparse overlays and mixed layouts can still misroute. No field confidence is inferred from orientation scores.

The input has a generated filename in a per-attempt directory. The child runs under Python isolated mode with a restricted environment. The coordinator checks size, MIME, extension, PDF and image signatures, document count limits and elapsed time. It stops the child process tree on timeout or lost lease and cleans temporary files. Only generated local inputs are passed to native programs. The temp quota checks generated files and bounds result size. It is not a filesystem quota. Native parsing is not an OS sandbox. Deploy resource limits, low privilege, isolated temporary volumes and denied network egress before processing customer files.

### 4.4 · Execution and permissions

After migrating an isolated database in order, provision a separate database login with membership in silora_document_worker and permission to SET ROLE. Keep silora_private outside exposed PostgREST schemas. Do not use a database owner as the runtime login. Configure TLS for remote connections. The worker uses psycopg 3.3.10 with its binary distribution for parameterized, short PostgreSQL transactions and explicit local roles. The original user repositories still use PostgREST. No Redis or queue server is needed.

The role may claim, retrieve scoped input, renew, record failure and finish. Claiming reuses the 4.2 SKIP LOCKED operation. A polling pass reclaims up to 20 expired leases and cancels up to 20 ineligible pending jobs. A lease is identified by job, worker UUID and generation. Renewal rechecks eligibility. Publication is fenced again in SQL. Cancellation or membership loss stops conversion at the next heartbeat. If the database is unavailable a lease can expire and be recovered on a later poll. Retry delays are bounded exponential backoff for transient storage, processing timeouts and connection failures. Application retries can be capped below the database maximum of three total attempts. Run workers with consistent configuration.

SIGINT or SIGTERM stops new claims and drains active lanes. JSON log events contain worker, document and job identifiers, attempt, retry count, initial expiry, lease renewal duration, safe error category and elapsed milliseconds. The ready event reports process startup. Monitor database reachability, renewals and overdue jobs separately. No network health endpoint is exposed by the worker.

### 4.5 · Classification and extraction

Headings, table columns and label combinations drive ten strategies. They cover invoices, bank statements, receipts, purchase orders, delivery challans, credit notes, debit notes, payment proofs, contracts and explicitly marked other documents. Conflicts and unknowns remain unresolved. Exact decimal strings, supported currencies, day-first Indian dates, ISO dates, English month names and GSTIN structure are checked locally. This does not authenticate a GSTIN or establish the correctness of a payment.

Each field stores raw text, optional normalized string, method, locator and an explicit reason for unavailable confidence. Line items retain zero-based row identities. Date ambiguity follows the day-first convention. Invalid values retain raw evidence. Duplicate and conflicting labels generate issues and candidate facts. A missing required field, ambiguous heading, validation issue or empty field list yields partial completion. No matching, reconciliation, fraud assessment, reports or external AI calls occur.

## Windows setup

From the repository root with Python 3.12 and the existing API virtual environment

```powershell
Push-Location services/api
.\.venv\Scripts\python.exe -m pip install ".[worker,dev]"
.\.venv\Scripts\python.exe -m venv .venv/converter
.\.venv\converter\Scripts\python.exe -m pip install "pip>=25.1"
.\.venv\converter\Scripts\python.exe -m pip install --group converter
.\.venv\converter\Scripts\python.exe -m pip check
Pop-Location
```

Production worker-only installs use `python -m pip install ".[worker]"`. Install native Tesseract and English traineddata or point TESSERACT_EXECUTABLE at an existing installation. This workspace uses the ignored services/api/.venv/tesseract/tesseract.exe. Verify with `--version` and `--list-langs`. The local English and orientation packs were fetched from tessdata_fast 4.1.0. English is the only evaluated language.

Use the existing root .env or injected settings. Never expose worker or Storage credentials to the web client. The existing SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY and SUPABASE_SECRET_KEY must refer to the same environment as WORKER_DATABASE_URL. The converter never needs them. No additional .env is required.

| Setting | Default or requirement |
| --- | --- |
| WORKER_DATABASE_URL | Dedicated PostgreSQL login, required by worker |
| WORKER_POLL_SECONDS / WORKER_LEASE_SECONDS / WORKER_HEARTBEAT_SECONDS | 2 / 90 / 20. Heartbeat must be less than half the lease |
| WORKER_MAX_ATTEMPTS / PROCESSING_CONCURRENCY | 3 total attempts / 1 lane per worker process |
| PROCESSING_TIMEOUT_SECONDS / PROCESSING_TEMP_BYTES | 120 per conversion / 100,000,000 per attempt |
| PROCESSING_MAX_BYTES / PROCESSING_MAX_PAGES / PROCESSING_MAX_PIXELS | 25,000,000 / 50 / 20,000,000 per raster |
| PROCESSING_FORMATS | pdf,png,jpg,jpeg,csv. DOCX and XLSX remain private upload and download only |
| PROCESSING_TEMP_DIR | Existing private scratch directory, defaults to system temporary storage |
| CONVERTER_PYTHON / TESSERACT_EXECUTABLE | Optional absolute paths. Defaults to converter under the API virtual environment and Tesseract on PATH or the local Windows fallback |
| OCR_LANGUAGES | eng. Use plus-separated installed language names |

Run the API and worker in separate terminals against a prepared database. This batch leaves hosted databases untouched.

```powershell
npm.cmd run dev:api
# Separate terminal, from the repository root
Set-Location services/api
.\.venv\Scripts\python.exe -m app.workers.run_processing
```

Use a verified Supabase bearer session with the prefix /api/v1/workspaces/{workspace_id}/documents/{document_id}.

| Method | Suffix | Behavior |
| --- | --- | --- |
| POST | /process | Send {"request_key":"<new UUID>"} and receive 202 with job_id. The server sets local-v1. Reuse the UUID on a retry. |
| GET | /processing-status | Latest job or null |
| GET | /processing-history?page=1 | Up to 50 jobs per page |
| POST | /processing-jobs/{job_id}/cancel | Requester or authorized administrator cancels active work |

Only active owners, admins and members can initiate. Reviewers can read. Upload alone never starts parsing. The extraction review screen and review API are deferred.

## Verify without hosted access

```powershell
node supabase/tests/replay.mjs
.\services\api\.venv\Scripts\python.exe scripts/evaluate_documents.py
Push-Location services/api
$env:SILORA_NATIVE_TESTS='1'
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check app tests
.\.venv\Scripts\python.exe -m ruff format --check app tests
.\.venv\Scripts\python.exe -m mypy app
Pop-Location
$tools = Join-Path $env:TEMP ("silora-tests-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $tools | Out-Null
npm.cmd install --prefix $tools --ignore-scripts --no-save --no-audit --no-fund @embedded-postgres/windows-x64@17.12.0-beta.19 pg@8.23.1
node supabase/tests/concurrency.cjs $tools --pipeline
```

The optional Windows harness uses a disposable native PostgreSQL cluster, the real FastAPI upload and enqueue handlers, an independent worker process, a restricted login and actual converter executables. Auth is synthetic, PostgREST is simulated by an HTTPX transport backed by SQL, and Storage is a loopback test server. Separate workers were started for two jobs. The integration asserts stored versions and source pages, status, request replay and unchanged original bytes. PGlite runs the independent SQL/RLS suites. Hosted Supabase identity, REST, Storage, native pgTAP and sustained production loads remain unverified.

## Local results and follow-up

The two-page invoice stored 19 fields. The scanned invoice stored four. The 17-file evaluation produced 12 completed and five partial results, with zero conversion failures. Category decisions matched 16/17, selected normalized values 60/62, page counts 17/17, anchors 32/34 and exact data rows 6/6. Character recall was 98.47%. Mean OCR string similarity was 85.31%. Converter median was 5.438 s and p95 was 8.353 s. See the corpus notes for denominators and limitations. The degraded image remained unknown. Independent review, real business layouts and multilingual quality remain open.

No worker should be enabled on hosted Supabase until grants, role provisioning and the two pending migrations are separately reviewed. Restrict and monitor the server Storage credential, which can access more objects than a single lease. Verify direct RPC usage, quotas and RLS on a separate environment. Roll back operationally by stopping new requests and draining workers. Preserve metadata and prior versions. Dropping populated relations would erase audit evidence.

Future checkpoints cover source verification and validation depth in 4.6, review UX in 4.7 and deployment, integration and quality gates in 4.8.

## Exact batch change manifest

Created

```text
services/api/pyproject.toml
services/api/app/integrations/__init__.py
services/api/app/integrations/document_engines/__init__.py
services/api/app/integrations/document_engines/contracts.py
services/api/app/integrations/document_engines/converter_entrypoint.py
services/api/app/integrations/document_engines/docling_adapter.py
services/api/app/integrations/document_engines/document_converter.py
services/api/app/integrations/document_engines/tesseract_adapter.py
services/api/app/api/document_processing.py
services/api/app/schemas/document_intelligence/processing.py
services/api/app/repositories/document_intelligence/worker_repository.py
services/api/app/services/document_intelligence/__init__.py
services/api/app/services/document_intelligence/classification.py
services/api/app/services/document_intelligence/extraction.py
services/api/app/services/document_intelligence/strategies.py
services/api/app/services/document_intelligence/validation.py
services/api/app/workers/__init__.py
services/api/app/workers/document_processing_worker.py
services/api/app/workers/run_processing.py
services/api/tests/local_pipeline.py
services/api/tests/test_document_conversion.py
services/api/tests/test_processing_worker.py
services/api/tests/test_document_extraction.py
services/api/tests/fixtures/document_intelligence/generate.py
services/api/tests/fixtures/document_intelligence/source.json
services/api/tests/fixtures/document_intelligence/ground_truth.json
services/api/tests/fixtures/document_intelligence/evaluation.json
services/api/tests/fixtures/document_intelligence/README.md
scripts/evaluate_documents.py
supabase/migrations/20261220000200_document_worker.sql
supabase/tests/database/document_worker.test.sql
docs/document-worker.md
```

Modified

```text
.env.example
README.md
services/api/pyproject.toml
services/api/app/config.py
services/api/app/main.py
services/api/app/schemas/document_intelligence/payloads.py
supabase/tests/concurrency.cjs
docs/architecture/architecture.mmd
docs/architecture/architecture.png
docs/architecture/system-design.md
docs/architecture/document-processing.md
docs/architecture/data-model.md
docs/architecture/security.md
docs/decisions/ADR-009-jobs.md
```

## Final batch update

The [4.6–4.8 report](document-intelligence.md) supersedes the earlier rollout steps. Apply the review integrity migration after the worker migration in approved environments. Staging and production require the socket broker and Linux isolation controls. Local development still supports the original synthetic worker path.
