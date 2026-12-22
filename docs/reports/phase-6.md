# Silora · Phase 5 closure and Phase 6 local report

## Scope

Phase 5.7–5.11 passed the local gate before work began on transaction intelligence. [The closure report](phase-5-closure.md) covers regeneration, direct access boundaries, exact-span PII evaluation, entity hardening, memory, retention dependencies and the original regression results. [The architectural decision](../architecture/reconciliation.md) explains the trust boundary and private version store. No new package, service, queue, model, environment variable or hosted change was introduced.

## Milestone status

| Milestone | Local behavior |
|---|---|
| 6.1 | Pydantic contracts distinguish input documents, observed fields, records, identity links, contextual evidence, candidates, decisions, balances and findings. |
| 6.2 | A confirmed latest extraction and ready governance are required. A bank row is an event. Invoice, receipt, payment proof, credit note and debit note fields are mapped by category. Explicit event types distinguish refunds and reversals. Purchase orders, challans, contracts and other documents provide context. |
| 6.3 | Exact reference, reviewer identity, monetary and date comparisons retain matched, missing, conflicting and different evidence. There is no numerical confidence or automatic posting. |
| 6.4 | Replay supports instalments, consolidated payments, partial balances, overpayments, explicit fees, credit and debit adjustments, refunds and reversals. |
| 6.5 | Case snapshots keep original inputs, canonical values, locators, comparison results, active decisions and calculations. The append ledger stores each reviewer, command and timestamp. |
| 6.6 | Review transactions on the case page provides a currency-separated overview, filters, source inspection, allocation, rejection, deferral, contextual finding resolution, reopening and decision history. |
| 6.7 | Latest inputs are hashed in PostgreSQL and checked again under locks at publication. Old decisions remain historical after changes. Concurrent requests cannot both advance the same version. |
| 6.8 | Synthetic evaluation and local regression results follow below. Deployment remains deferred. |

## Data flow and contracts

Apply the two local migrations after the previous Phase 5 schema in order. The first adds protected corrected reports, worker leases, an operator inventory, audit metadata, an identity guard and a scoped projection reader. The second adds one RLS-enabled private case version table and functions for input selection, authenticated reads and trusted append. The disposable test bootstrap simulates service_role. No production identities were provisioned. The existing secret is used only by the backend writer. Review the effective service-role privileges before deployment.

GET /api/v1/workspaces/{workspace_id}/cases/{case_id}/reconciliation reads a preview or the current replay, including version, digest, stale flag, result and history. POST on the same route accepts a UUID request_id, expected version, digest, action, target, optional positive exact amount string, include_fee and reviewer note. Actions are start, confirm, reject, defer, resolve and reopen. Target is a returned pair or finding ID. An identical retry returns current state without a second append. A changed key payload or stale binding fails with 409. Invalid decisions fail with 422. Role violations fail with 403. A save followed by a failed read can have committed. Reload before retrying.

The worker handles expensive document and governance work. Synchronous replay limits interactive cases to 250 records, 2,000 retained comparisons and a bounded result size. The database owns membership checks, locking and immutable persistence. All money logic runs in Python. Historic snapshots remain private. The UI displays commands and actor IDs, with record IDs where sources have changed. There is no historical snapshot browser.

## Rules and uncertainty

1. Resolve explicit original-payment references for returns. Require a unique original, compatible currency and opposite explicit direction. Check return chronology when both dates exist.
2. Compare explicit payment references, then invoice identifiers. A comma or semicolon separates listed invoice references on payments. Compare exact values. Missing references are unknown. Contradictory explicit values block allocation.
3. Use only direct, current same or distinct reviewed party pairs. Raw names are evidence for a human. Equal spelling, fuzzy similarity and transitive chains carry no authority.
4. Compare currency, amount and chronology. A date difference before the invoice is a review cue and can be an advance payment. An equal amount alone can surface an ineligible comparison. A different amount can support a valid partial settlement. At least one positive reference, direct identity or original payment link is necessary. Hard conflicts take precedence.
5. Repeated invoice numbers, same payment references or otherwise indistinguishable unreferenced events remain duplicate candidates. Exact proof, receipt and bank references surface supporting links and conflicting fields. Duplicate candidates are excluded from posting and invoice totals until the source ambiguity is resolved. An exact purchase order reference can connect an invoice or challan for context. There is no autonomous deduplication or allocation optimization.

The engine retains relevant comparisons, including weak or contradictory candidates. It does not store the Cartesian product of unrelated pairs. Original values, transformations, locator, extractor, correction revision and explicit missing or invalid inputs remain inspectable. Corrected party observations do not inherit old identity decisions.

## Arithmetic and findings

Positive Decimal inputs use at most two fractional digits, with whole JPY amounts. No rounding of excess precision, binary float conversion, implicit currency or FX conversion. A currency prefix without a separate currency field cannot qualify a source. The signed invoice balance is original total plus allocated debit notes minus allocated credit notes minus allocated payments minus explicitly applied deductions plus allocated returns. A negative result is overpaid. Positive invoice balances alone contribute to outstanding per currency. Event remainder equals original event amount less allocations. A fee must be explicitly extracted and selected once. Returns per invoice cannot exceed that invoice's confirmed original allocation. A credit cannot reduce adjusted face value below zero. A replacement decision recomputes from zero and cannot orphan a dependent return.

Findings distinguish arithmetic differences, evidence gaps and contradictions. These include amount and date differences, party or reference conflicts, duplicate candidates, missing payment evidence, missing invoice references, leftover payments and adjustments, outstanding amounts, overpayment, direction mismatches, insufficient evidence, invalid sources and unsupported currency conversion. An arithmetic comparison is not a conclusion that an instalment was wrong. Contextual amount, date, reference-gap and insufficient-evidence findings can be explained and reopened. A note never changes money or clears a hard contradiction. Outstanding amounts reflect reviewed evidence only and are not legal claims.

## Synthetic verification

From services/api use the worker Python interpreter with PYTHONPATH set to the current directory. Run tests/test_reconciliation.py for the timed benchmark and pytest for the full checks. The input table contains 19 labelled cases. Exact eligible invoice-event pair IDs yielded 17 true positives, no false positives and no misses. The scripted decisions posted 15 of 15 intended pair amounts with no incorrect posting. Eight of 19 cases (42.1%) had no confirmed allocation, including a deliberately undecided early payment. This measures the scripted review outcome. No autonomous match was made. All 19 expected invoice residual vectors and all 18 required finding checks passed. The finding test checks presence, not the precision of every additional finding.

Additional unit cases cover opposite-direction requirements, insufficient references, fees without evidence, over-allocation, same versus distinct identities, overlapping bank and payment proof evidence, order context, duplicate invoice suppression, stale versions, failure handling and exact JPY units. The benchmark is a small in-memory scenario loop with repeated replay and assertions. It excludes database, network, OCR, browser and human time. This is a development dataset and cannot estimate customer false-match rates.

## Limits and next checkpoint

* Ambiguous duplicates may block legitimate instalments. Distinguish them with reviewed source evidence. No automatic choice of a primary payment, hidden offset, pro-rata split or conversion. There is no separate duplicate adjudication workflow.
* Bank direction is recorded as reported. No inference about who owns the account. Return classification requires explicit labels and a usable original reference. Unsupported formats and unconfirmed fields can require additional document review. A note explaining a discrepancy is not evidence of payment.
* Interactive limits, full history reads and whole-case invalidation prioritize reproducibility in small cases. Benchmark larger cases, add historical snapshot navigation and verify performance and resource limits before wider use.
* Sensitive projections and reviewer notes add retention dependencies. Include the private case ledger in the deletion inventory. No retention periods, consent rules, destruction procedure, access-purpose policy or legal obligations were selected. Business approval remains outstanding.
* No hosted migrations, production secrets, Linux isolation claims or external model decisions. Verify restore, migration rehearsal, worker permissions, JWT and Storage/RLS boundaries, privileged logging, deletion handling and real-world extraction quality before considering a pilot. Recommend a deployment-readiness and representative-data evaluation checkpoint. No Phase 7 work was started.

## Final local verification

| Check | Result |
|---|---|
| Native Python regression | 208 passed with one Starlette TestClient deprecation warning |
| Python quality | Ruff lint and formatting passed on 97 files, mypy passed on 81 application files, both pip checks passed |
| Complete local schema replay | 142 SQL assertions passed |
| PostgreSQL 17.12 | Competing reconciliation decisions produced one commit and one conflict. Exclusive projection claim, enqueue, extraction and entity races passed. |
| Native processing | All ten categories passed with synthetic identity and Storage. Repeated case publication returned the same version. Phase 5 recovery verified broker separation, restart and unchanged originals. |
| Web | ESLint, Prettier, TypeScript, ten Vitest tests and optimized Next.js build passed |
| Browser | Ten Playwright journeys passed after restarting the stack and disambiguating the Refresh reconciliation control |
| Benchmark | 380 in-memory scenario runs, median 1.098 ms and P95 2.683 ms in the final run. Under parallel test load P95 reached 7.173 ms. |

The mobile fixture processed a synthetic invoice for INR 11,800 and proof for INR 5,000. The API rejected a 5,001 allocation, accepted 5,000 and retained the 6,800 balance and note after reload. A subsequent document exposed stale state. Loopback tests used actual FastAPI, native conversion and PostgreSQL with simulated Supabase authentication, PostgREST transport and Storage. They do not verify hosted authorization.

## Change inventory

- README.md
- apps/web/e2e/auth.spec.ts
- apps/web/src/features/cases/detail.tsx
- apps/web/src/features/documents/governance.ts
- apps/web/src/features/documents/standardization.tsx
- apps/web/src/features/reconciliation/contracts.test.ts
- apps/web/src/features/reconciliation/contracts.ts
- apps/web/src/features/reconciliation/decision.tsx
- apps/web/src/features/reconciliation/evidence.tsx
- apps/web/src/features/reconciliation/workspace.tsx
- docs/architecture/architecture.mmd
- docs/architecture/architecture.png
- docs/architecture/data-model.md
- docs/architecture/reconciliation.md
- docs/architecture/security.md
- docs/reports/phase-5-closure.md
- docs/reports/phase-5.md
- docs/reports/phase-6.md
- services/api/app/api/reconciliation.py
- services/api/app/auth.py
- services/api/app/main.py
- services/api/app/repositories/document_intelligence/worker_repository.py
- services/api/app/repositories/reconciliation.py
- services/api/app/schemas/document_intelligence/payloads.py
- services/api/app/schemas/governance.py
- services/api/app/schemas/reconciliation.py
- services/api/app/services/access_audit.py
- services/api/app/services/document_intelligence/strategies.py
- services/api/app/services/document_intelligence/validation.py
- services/api/app/services/governance/detection.py
- services/api/app/services/governance/pipeline.py
- services/api/app/services/reconciliation/__init__.py
- services/api/app/services/reconciliation/ingestion.py
- services/api/app/services/reconciliation/matching.py
- services/api/app/services/reconciliation/review.py
- services/api/app/services/reconciliation/settlement.py
- services/api/app/workers/document_processing_worker.py
- services/api/tests/evaluate_privacy.py
- services/api/tests/local_pipeline.py
- services/api/tests/test_governance.py
- services/api/tests/test_reconciliation.py
- supabase/migrations/20261222000100_governance_revisions.sql
- supabase/migrations/20261223000100_reconciliation.sql
- supabase/tests/concurrency.cjs
- supabase/tests/database/document_intelligence.test.sql
- supabase/tests/database/governance.test.sql
- supabase/tests/local-bootstrap.sql
