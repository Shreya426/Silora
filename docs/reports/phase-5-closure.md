# Phase 5 technical closure

## 5.7 Corrected evidence

Apply 20261222000100_governance_revisions.sql after 20261221000100_governance.sql in disposable local tests only. The worker polls for latest corrections in each normal lane before claiming the next document. SKIP LOCKED plus an expiring five-minute ticket protects work. An immutable report uses the extraction ID and latest correction revision. Later confirmations alone do not change the input. Publication rechecks the latest version, correction, ticket and live document under locks. A crashed worker can lose its lease. A recorded failure is terminal for that revision. A subsequent correction can regenerate. Superseded intermediate corrections remain in history even if never projected.

Privacy shows original machine pages. Standardization reports pending or failed while displaying the machine snapshot, then shows corrected canonical fields. Each protected field has a fact ID, nullable correction revision and offsets within the synthetic field label plus effective value. These offsets do not describe the original page. The original extraction and review remain authoritative. The restricted endpoint returns the new protected fields. No reconstructed document or external export is produced.

## 5.8 Access path review

* SSR and browser requests use the existing workspace API. The ASGI observer logs route name, UUID resources, verified actor if available, timestamp, HTTP status, generated request ID and optional opaque X-Purpose-ID. This is caller-supplied context only. Denied requests may lack a verified actor. No request paths, queries, field contents or exception details are included. Configure access log scrubbing independently at server and proxy level.
* API original and extraction reads require a successful database audit before retrieval. Governance RPC reads check the role and live resource before inserting the event. The audit is evidence of authorization. HTTP telemetry describes the response status, not successful consumption. Its sink is best effort, separate from mandatory database writes. Correlation IDs for the two streams are independent.
* The broker checks a live lease. Worker logs identify the job and workspace on original retrieval. Corrected field access and publication share a database ticket and record the initiating reviewer. Direct Storage, privileged SQL, authorized PostgREST reads of existing public facts or history, backups, administrative exports and bypass-role access require separately verified platform audit. RLS controls access but cannot log arbitrary SELECTs. Do not treat the application audit as complete hosted coverage.

## 5.9 Synthetic English evaluation

From services/api set PYTHONPATH to the current directory and run the worker Python interpreter on tests/evaluate_privacy.py. Exact type and half-open offsets count once per example. Seventeen strings contain fourteen intended positives. Initial precision was 65%, recall 92.86%. Avoiding business labels, field headings and exact typed identifiers as names reduced extra person labels from five to zero on this same development set.

| Entity | TP | FP | FN | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| Person |2|0|0|100%|100%|
| Phone |2|1|0|66.67%|100%|
| PAN |1|1|0|50%|100%|
| UPI |1|0|1|100%|50%|
| Aadhaar including masked |2|0|0|100%|100%|
| Email, home address, GSTIN, IFSC and account, each |1|0|0|100%|100%|
| Total |13|2|1|86.67%|92.86%|

A nested PAN within GSTIN is deliberately preserved as an overlap. A numeric order reference resembles a phone. An unknown UPI handle was missed. English small-model NER and labelled rules do not establish multilingual, OCR or production accuracy. No language beyond English is supported.

## 5.10 Identity

One observation per extraction fact owns its normalized alias. Aliases are nonunique across owners. Pairs use ordered IDs, scoped foreign keys and optimistic revisions. Same-identity decisions with two unequal explicit identifiers now fail. Distinct or defer supersedes a previous decision without deleting it. No transitive or fuzzy merge. Corrected observations remain outside machine pair decisions pending independent identity review. No master record is needed.

## 5.11 Resources and unresolved decisions

In one Windows run the detector process peak rose from 87,126,016 to 138,874,880 bytes loading the model and to 141,287,424 bytes across eight passes with four callers sharing one locked detector (4.86 seconds). This isolates the detector, excludes converter children and differs from full worker peaks. Keep a single lazy model per worker. No capacity recommendation follows. Converter scratch cleanup remains scoped to owned jobs. Corrected projections stay in PostgreSQL and create no scratch files. Protected previews remain sensitive even when masked.

The operator-only retention_inventory view counts dependent rows, including soft-deleted documents. This is a planning aid, not a purge procedure. Inventory object storage, job logs, linked decisions, exports, backups and downstream derivatives separately. Retention windows, consent, permitted purposes, holds, deletion procedures, backup handling and rights requests require business approval. No policy or deletion schedule was enabled. Hosted role tests, platform logging, actual Linux isolation and the Phase 4 deployment gates remain open.

## Local gate

Passed 166 pytest tests, Ruff checks and formatting, mypy on 73 application files, both pip checks, 133 SQL assertions, 8 Vitest tests, frontend lint, formatting, typecheck and 9 Playwright journeys. Native PostgreSQL 17.12 verified concurrent projections and entity decisions. All ten document categories passed the local pipeline. Abrupt worker exit, expired broker ticket, restart and unchanged PDF and scan passed. Worker peaks were 196,595,712 and 195,846,144 bytes excluding child processes. The local gate is closed with the external audit and policy dependencies above. One existing TestClient deprecation warning remains.
