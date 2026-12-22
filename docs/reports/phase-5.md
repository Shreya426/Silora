# Silora Phase 5 · Local governance

## 5.1 · Boundaries

Original bytes stay in private Storage. The Phase 4 immutable facts and append-only corrections are authoritative. Version-scoped derived results remain confidential, including masked text. Personal, business-sensitive and potentially personal are technical classifications. Ambiguous ownership stays protected. The local policy forbids outbound processing. No expiry, consent, jurisdiction or customer policy is implied. The new migration follows all Phase 4 migrations. Private audit events store references and event types without values. The caller identity comes from auth.uid(). Read events describe authorization attempts before delivery, not proof that bytes were consumed.

## 5.2 · Detection

The worker combines an in-process Presidio EntityRecognizer and local spaCy English PERSON entities. It records zero-based half-open character offsets into page blocks joined with a newline, retaining overlaps for review. No calibrated score is available for these rules or spaCy spans. PAN, GSTIN, Aadhaar, IFSC and labelled account patterns are indicators only. Checksum, ownership and authenticity are not asserted. Residential and personal financial labels are English only. Synthetic fixtures are regression examples, not a labelled benchmark.

## 5.3 · Restricted preview

GOVERNANCE_REDACTION_MODE selects label (default) or mask at worker startup. Overlapping spans are covered by their union. Presidio Anonymizer transforms each union and the result must equal the expected opaque token or complete mask. A mapping pairs half-open input and preview offsets. Unmatched text is suppressed except for fixed structural headings and delimiters. The representation preserves approximate structure, not readable prose or a shareable PDF. Mask length and labels still disclose metadata. No preview is approved for external use. No new temporary files or outbound models are used.

## 5.4 · Canonical values

The canonical-1 layer reuses Phase 4 date, amount, quantity and currency logic. It refuses ambiguous numeric date order and competing labels. Identifier cleanup validates format, never identity. Explicit units map through a small dictionary without conversions. Missing data stays absent. Fact path and row resolve the original immutable value and source within the parent extraction. Canonical values describe the machine version. Review overlays remain distinct. Scalar transformations do not require a dataframe.

## 5.5 · Entity review

Each immutable observation retains its source fact, role, display spelling, punctuation-folded alias and optional explicitly bound identifier. Exact aliases and equal identifiers suggest pairs. Different explicit identifiers on one alias are flagged. Matching never merges records. A reviewer records same, distinct or defer against the pair revision. Decisions are append-only and workspace-scoped. A newer extraction or machine snapshot with later corrections blocks resolution. Polars groups larger alias batches, while small collections use Counter. Unlabelled invoice GSTINs do not establish seller ownership.

## 5.6 · Integration

The existing worker converts the original once. Phase 4 extraction runs first. The local pipeline scans parsed page text, masks sensitive spans, canonicalizes structured fields and emits entity observations. The worker submits both results to a single database transaction. An unavailable detector or invalid derived report records a failed snapshot without substituting raw content. A database transaction failure follows the existing retry and lease rules. A new explicit processing request creates another immutable version. Older versions without reports show a legacy state. Governance is a machine snapshot, not a recomputation of human corrections.

### Installation and boundaries

Use the existing worker requirements in the API environment and retain the separate converter interpreter. Added presidio-analyzer and presidio-anonymizer 2.2.366, spaCy 3.8.11, en_core_web_sm 3.8.0 and Polars 2.2.0. The model wheel installs from the official spaCy release during provisioning. Inference only loads installed artifacts. No customer text is transmitted to an external service. No Groq, matching, orchestration or financial scoring is involved. The web app never loads the model. Setting GOVERNANCE_REDACTION_MODE is optional. No second environment file is required.

Apply nothing to hosted services during Phase 5. For local replay the additive 20261221000100_governance.sql follows 20261220000300_review_integrity.sql. Four RLS-enabled private tables store audit events, one report per extraction, indexed observations and versioned pair decisions. These use default-deny RLS and no direct user grants. Security-definer functions pin search paths, recheck scope and derive the identity from the session. The publisher is restricted to the job role. Private tables are not exposed in PostgREST. Processing events attribute the request to the initiating user. The worker log records operational IDs and status only.

### API and review

From a document row open Review. Owners, admins and reviewers can switch between Extraction, Privacy and Standardization in the same dialog. Privacy unmounts the source viewer, hides the filename and loads a dedicated restricted preview response. Existing authorized users can still see the original through Phase 4. This is an internal review tool, not a redacted-only sharing permission. Standardization deliberately displays restricted values. Resolve candidate pairs as same, distinct or deferred. A mismatch in expected revision returns HTTP 409. Restrictive actions on archived or superseded sources are denied. The first 100 candidates are shown. Historical decisions remain in the database and the interface shows the latest pair decision.

All routes use the existing authenticated /api/v1/workspaces/{workspace_id}/documents/{document_id}/extractions/{extraction_id} prefix.

| Route | Result |
| --- | --- |
| GET /privacy | Status, policy, mode, protected pages, detections and source-to-output mappings. No canonical values or human notes. |
| GET /standardization | Canonical values, transformations, findings, observations, repeated aliases, candidate pairs and correction flag. |
| POST /resolutions | Accepts left_id, right_id, expected_revision and decision. Returns the committed revision. |

Document and extraction identity come from the route and the composite database binding. A field path plus optional zero-based row identifies the source fact within that extraction. The original value, locator and machine confidence remain available through Extraction. The redaction model never fills missing confidence. Identifier validation here checks shape, not authenticity. Only explicitly labelled seller GSTINs are attached to seller observations. Bank account keys require explicit IFSC and an unmasked account. Alias grouping is exact after case and punctuation folding. Results are suggestions, not canonical legal identities.

### Release gates and limitations

- No approved retention period, consent policy, deletion workflow or legal basis is assumed. Agree on access purpose, retention, deletion, subject requests, holds and backups for each data class. Audit rows record Silora API access, not every possible database administrator or direct Phase 4 REST read. Direct audit RPC invocation can record an access attempt without subsequent delivery.
- A privacy report can fail independently and needs explicit reprocessing. Protect full derived snapshots as sensitive data. Labels, lengths and offsets may disclose structure. Text previews do not remove embedded data from original PDFs, images, metadata or spreadsheets. Existing access controls still protect the originals.
- The pipeline serializes local NLP within a worker instance. Per page limits are 100,000 characters and 2,000 detected spans, with 400,000 document characters and an 8 MB database report limit. Benchmark memory and queue delays before sizing production. English and labelled formats have blind spots. No precision or recall estimate is supported by this small synthetic set.
- Expand tests with approved independently annotated OCR and regional-language material. Before rollout, verify Linux sandboxing, broker transport, resource limits, real hosted identities, Storage, RLS, backup recovery and privacy controls in the [deferred readiness checkpoint](phase-4-readiness.md). No hosted migration, production account or customer-data test was performed.
- Recommended next work is a review of canonical field semantics, source correction handling, entity resolution quality and permission boundaries with synthetic case examples. Future transaction work requires separate approval.

## Verification record

Local, synthetic only. The policy boundary passed before recognizer integration. Detection reached 14 tests, redaction 16, normalization 33 and entity grouping 34. Subsequent API and governance regression checks include additional coverage. These intermediate counts overlap.

| Final check | Result |
| --- | --- |
| Backend | 162 tests passed with native engines. Ruff and formatting passed for 86 files. Strict mypy passed on 72 application files. Both Python environments passed pip check. FastAPI TestClient emitted the existing HTTPX deprecation warning. |
| Local SQL | 122 checks passed in PGlite with simulated Supabase helpers. Includes 16 governance assertions for read separation, audit events, stale revisions, competing identifiers, immutable decisions, role restrictions and tenant boundaries. |
| Web | 8 Vitest checks and 9 Playwright tests passed. TypeScript, ESLint, Prettier and the Next.js production build passed. npm ls reported the existing optional @emnapi/runtime and @img/sharp-wasm32 packages as extraneous. |
| Recovery and contention | A committed claim survived abrupt process exit. The broker lost access after lease expiry and the restarted worker published successfully. Two real PostgreSQL sessions competed on one entity pair. Exactly one decision committed and the blocked reviewer received PT409. |
| Native integration | PostgreSQL 17.12 replayed the populated sequence. Digital and scanned invoices produced 19 and four fields, respectively, with byte-identical downloads after review. The 10-category run verified privacy and canonical endpoints and reloaded decisions, including rejection of a partial invoice. |
| Browser | A mixed native and scanned PDF was uploaded, processed, inspected in Privacy and Standardization, corrected, confirmed and reprocessed. The original corrected version remained accessible. The mobile decision UI used a mocked conflict pair. The joined browser scenario used the live local API, worker, PostgreSQL and OCR. Login, case metadata, PostgREST transport and Storage were simulated. |

For reproduction, use the [local Phase 4 test harness](../document-intelligence.md) with the updated worker requirements. Run the default, SILORA_LOCAL_PIPELINE, SILORA_ALL_CATEGORIES and SILORA_RECOVERY variants separately. The dedicated database race command is `node supabase/tests/concurrency.cjs . --governance`. Synthetic detector cases have annotated entity expectations and span checks. They are insufficient to estimate real-world recall or precision.

## Phase 5 change manifest

Repository-relative paths below exclude the ignored virtual environment, local model download, caches and disposable databases.

### Created (17)

- `apps/web/src/features/documents/governance.ts`
- `apps/web/src/features/documents/privacy-preview.tsx`
- `apps/web/src/features/documents/standardization.tsx`
- `docs/decisions/ADR-011-local-governance.md`
- `docs/reports/phase-5.md`
- `services/api/app/repositories/governance.py`
- `services/api/app/schemas/governance.py`
- `services/api/app/services/governance/__init__.py`
- `services/api/app/services/governance/detection.py`
- `services/api/app/services/governance/entities.py`
- `services/api/app/services/governance/normalization.py`
- `services/api/app/services/governance/pipeline.py`
- `services/api/app/services/governance/policy.py`
- `services/api/app/services/governance/redaction.py`
- `services/api/tests/test_governance.py`
- `supabase/migrations/20261221000100_governance.sql`
- `supabase/tests/database/governance.test.sql`

### Modified (26)

- `README.md`
- `apps/web/e2e/auth.spec.ts`
- `apps/web/src/features/documents/extraction-review.tsx`
- `apps/web/src/features/documents/intelligence.test.ts`
- `apps/web/src/features/documents/review.css`
- `docs/architecture/architecture.mmd`
- `docs/architecture/architecture.png`
- `docs/architecture/data-model.md`
- `docs/architecture/privacy-and-pii.md`
- `docs/architecture/security.md`
- `docs/architecture/system-design.md`
- `services/api/app/api/documents.py`
- `services/api/app/api/extraction_review.py`
- `services/api/app/config.py`
- `services/api/app/repositories/document_intelligence/worker_repository.py`
- `services/api/app/repositories/postgrest.py`
- `services/api/app/schemas/document_intelligence/payloads.py`
- `services/api/app/schemas/document_intelligence/processing.py`
- `services/api/app/services/document_intelligence/review.py`
- `services/api/app/services/document_intelligence/strategies.py`
- `services/api/app/workers/document_processing_worker.py`
- `services/api/app/workers/run_processing.py`
- `services/api/pyproject.toml`
- `services/api/tests/local_pipeline.py`
- `services/api/tests/test_processing_worker.py`
- `supabase/tests/concurrency.cjs`

See [technical closure](phase-5-closure.md) for corrected projections, audit boundaries and measured synthetic results.
