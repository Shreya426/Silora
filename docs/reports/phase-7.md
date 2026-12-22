# Phase 7 · Local financial intelligence

7.1. One case, one current reconciliation version and one inclusive calendar window per run. The previous 3–12 equal windows are historical context. Evidence references retain extraction and review revisions. A record ID includes the extraction plus row. Rule version 1 belongs to financial-1. Reviewer decisions remain separate.

7.2. Document nodes connect to role-specific field observations. Reviewed seller bank account and branch pairs use opaque references. No account number is sent in the analysis. Allocation edges require Phase 6 confirmation. Historical and current confirmed payments enter statistics only once per event. Undated, invalid, reversed and partial activity is excluded from movement statistics.

7.3. NetworkX computes components, degree centrality and shortest paths on confirmed undirected evidence links in O(V+E). Exact unweighted betweenness is O(VE) and omitted above 180 nodes. Payment direction is retained separately for two-step, common-recipient and reciprocal relationships. Grouping requires an explicitly reviewed hub linked to every member and no distinct decision in the group. No stored identities are merged.

7.4. Rules separate payer, recipient and currency. The analysis uses explicit payment-party facts. Three identical amounts, three round multiples of 1,000, three events in two adjacent calendar dates, or two one-day intervals trigger descriptive checks. Optional thresholds are per currency. Two observations at 90–100% excluding the upper bound or same-day sub-threshold totals reaching it trigger independent cues. No cause is inferred.

7.5. Frequency compares the current count to a configurable multiple of the median over equal historical windows, including zero buckets after the three-populated-window gate. Six historical payments enable the maximum of median plus three MAD, Q3 plus 1.5 IQR and 1.5 times median. Current median and gap checks need three current events. Related findings group only across two or more categories for the same subject, currency and run. References are deduplicated. Screening settings are engineering defaults, not approved business limits.

7.6. Case reviewers open Explore relationships. Run a dated analysis or reopen a current version. The graph shows historical context alongside current evidence. Drag nodes or background, inspect nodes and links, search, filter, highlight a shortest path, fit, zoom, switch palette, enter fullscreen or explicitly save a private PNG. The diagram is a local SVG force layout. Financial fields and network metrics originate in FastAPI. The investigation view separates coverage, automated findings, indicators and append-only reviewer actions.

## 7.7 Integration and authorization

PostgreSQL is authoritative. A single additive migration introduces private analysis_runs and finding_reviews with default-deny RLS, composite case references and append-only triggers. NetworkX 3.5 is the only new runtime dependency. The web client has no direct database writes. The API uses the authenticated read and review RPC, with a separate backend-only publication RPC. A case lock serializes competing writes. A changed source digest or reconciliation version invalidates the earlier run. Earlier run metadata stays listed while new decisions and detailed reads against stale versions fail. Reload after uncertain delivery. Existing authenticated request audit and evidence access events apply.

Routes use /api/v1/workspaces/{workspace_id}/cases/{case_id}/intelligence. GET lists run metadata. POST accepts start, end, periods, multiple and an optional threshold with matching currency. Repeated requests against unchanged evidence return the same saved run. GET /{run_id} returns the graph, metrics, source index, findings and decision history. GET /{run_id}/path accepts source and target IDs and returns a shortest undirected confirmed evidence path. It does not imply money flow. POST /{run_id}/reviews accepts finding, expected prior review count, action and note. Actions are observed, dismissed and deferred. Coverage messages are not review decisions.

### Evidence interpretation

Invoice seller and buyer, payment payer and recipient, account holder, organization, individual and vendor observations remain tied to exact fact IDs. The graph also contains invoices, payment records, statement transactions, contextual records, adjustments, opaque bank accounts and identifiers. Confirmed links describe the actual documented role or allocation. Dashed links are outside confirmed traversal. Names never establish identity. A shared account requires equal validated account digits and IFSC in confirmed sources. New invoice labels include Seller Bank Account and Seller IFSC. Legacy evidence needs reprocessing to extract those fields. A shared identifier uses the pre-existing explicit seller GSTIN observation only.

A flow requires fully allocated payment evidence, an explicit party and no return. Confirmed payment evidence and its invoice must be in the analysis span. The payment event is counted once even when allocated across several invoices. Partial or returned events remain visible where valid but do not enter the statistical baseline. A reported payer or recipient is not necessarily the account owner. Rules use posting dates at day precision. Screening covers same-value patterns, repeated ordered pairs, exact threshold bands, historical amount and interval deviations, weekday changes, inactivity, concentration, new counterparties, bursts, two-hop and reciprocal flow, common recipients, repeated direct flows, new components and density changes. Concentration compares the leading identified recipient with its own prior share and requires three current payments, at least 75% share and a rise of at least 30 percentage points. Network density uses the separately active populations in each span.

### Boundaries

A case inherits the Phase 6 interactive size limits. Large analyses are rejected above five MB of serialized output. Work is synchronous and bounded. There is no new queue. Missing evidence is not a zero-activity guarantee. A seasonal change can trigger a count deviation. Calendar adjustments, business thresholds, retention, exports, consent, access-purpose and deletion rules require business review. No risk score, fraud finding, legal conclusion or external model is used. Screenshot and PNG files contain visible labels. Keep them private.

Production remains deferred. Rehearse migrations and restore, verify real JWT, Storage and database permissions, validate Linux isolation, resource limits and logging, and evaluate representative authorized records before deployment. A future Phase 8 may consume immutable finding IDs, evidence references, rule versions and reviewer dispositions with explicit access checks. Leave calculations and graph construction in the deterministic service. No orchestration, LLM, reporting platform or hosted migration was added.

## Synthetic evaluation

Run the worker Python interpreter from services/api with PYTHONPATH set to the working directory. Execute tests/evaluate_intelligence.py for the labelled benchmark and pytest tests/test_intelligence.py for complete graph, path, grouping, deterministic replay and boundary assertions. The 26 fixtures predeclare one focal rule each. Coverage and eligibility are control tasks, not anomaly classes. The test checks exact expected rule presence, including negative controls. It does not score every possible output. These examples are tiny, intentionally constructed and unsuitable for estimating accuracy on customer records.

| Family | TP / FP / FN / TN | Precision | Recall | FPR | FNR | Median / P95 ms | Peak bytes |
|---|---|---|---|---|---|---|---:|
| Amount | 1 / 0 / 0 / 1 | 100% | 100% | 0% | 0% | 0.691 / 4.585 | 20218 |
| Frequency | 1 / 1 / 0 / 1 | 50% | 100% | 50% | 0% | 1.140 / 3.921 | 30015 |
| Sequence and split | 2 / 0 / 0 / 1 | 100% | 100% | 0% | 0% | 0.917 / 1.542 | 24876 |
| Counterparty | 2 / 0 / 0 / 1 | 100% | 100% | 0% | 0% | 1.213 / 3.475 | 40513 |
| Shared relationships | 2 / 0 / 0 / 1 | 100% | 100% | 0% | 0% | 2.184 / 5.241 | 48398 |
| Temporal | 2 / 0 / 0 / 1 | 100% | 100% | 0% | 0% | 0.738 / 1.142 | 26076 |
| Network | 2 / 0 / 0 / 1 | 100% | 100% | 0% | 0% | 0.983 / 2.097 | 17757 |
| Coverage | 1 / 0 / 0 / 1 | 100% | 100% | 0% | 0% | 0.535 / 3.634 | 18707 |
| Eligibility | 1 / 0 / 0 / 3 | 100% | 100% | 0% | 0% | 2.334 / 4.351 | 60063 |

All 59 outputs had a version, explanation, observed value, baseline and resolvable synthetic record references. This checks presence and reference integrity. It does not measure human comprehension. The seasonal fixture intentionally supplies the same count pattern as an unexpected increase. A count-only test cannot distinguish the two. Reviewers see a seasonal caveat. Timing covers 260 in-memory fixture executions, including assertions, with median 1.125 ms and P95 3.921 ms. Peak is the maximum incremental Python allocation traced for one warmed fixture in each family. It excludes resident models, native allocations, browser rendering, network and database time.

## Acceptance walkthrough

1. Shared account. Two independently confirmed invoice PDFs name different synthetic suppliers and contain the same seller account and IFSC. Inspect shared_account, open the two original records, then select one supplier and choose the other as the path destination. An opaque account node connects them. The finding does not establish ownership or intent.
2. Payment frequency. The combined test constructs a reviewer-confirmed identity hub, one historical receipt in each of four 31-day windows, then three in the current window. The observed count is three against a median of one. Evidence links include all supporting payment events and invoices. Equal names alone cannot produce this comparison.
3. Indirect relationships. The intermediary in that fixture also sends a payment to a separate vendor. The directed analysis identifies a two-step route and retains both legs. The explorer separately answers shortest confirmed evidence paths. Do not equate an arbitrary undirected path with a transfer of funds.

## Verification record

* 219 Python regression tests passed with one existing Starlette TestClient deprecation warning. Ruff and mypy passed, with 90 typed application files. Both API and converter pip dependency checks passed.
* 156 local SQL assertions passed with simulated Supabase helpers, including private table denial, cross-workspace rejection, immutable history, idempotent publication and stale run rejection. A separate PostgreSQL 17.12 concurrency test verified competing finding reviews yield exactly one success and one conflict.
* All ten document categories passed the native local pipeline. Recovery after abrupt worker termination, broker isolation, ticket expiry, restart and unchanged originals passed. The two worker peak working sets were 196,939,776 and 195,846,144 bytes excluding converter children.
* ESLint, Prettier, TypeScript, the optimized Next.js build, 11 Vitest tests and all 10 Playwright journeys passed. The final browser run took 2.5 minutes and exercised node selection, fullscreen, PNG export and review persistence. The browser fixture uses real FastAPI, native document conversion and PostgreSQL with simulated auth, PostgREST transport and Storage. The shared-account test uses two actual synthetic PDFs, checks account-number suppression, saves a reviewer action and requests the confirmed path. The frequency and directed route checks use synthetic reviewed Python contracts.
* The optional dense visual fixture renders 219 nodes and 354 edges from 36 synthetic invoices and 36 confirmed payments. Its analysis data comes from a test-only response, not a hosted case. Recreate the captures by setting SILORA_GRAPH_DEMO and SILORA_LOCAL_PIPELINE to 1 and running node supabase/tests/concurrency.cjs . --pipeline with the local test dependencies. See [dense graph](../architecture/graph-dense.png), [shared account](../architecture/graph-dark.png) and [light theme](../architecture/graph-light.png).

## Change inventory

### Created

- apps/web/src/features/intelligence/atlas.css
- apps/web/src/features/intelligence/evidence.tsx
- apps/web/src/features/intelligence/explorer.tsx
- apps/web/src/features/intelligence/graph.tsx
- apps/web/src/features/intelligence/investigation.tsx
- apps/web/src/features/intelligence/layout.test.ts
- apps/web/src/features/intelligence/layout.ts
- apps/web/src/features/intelligence/panel.tsx
- apps/web/src/features/intelligence/types.ts
- docs/architecture/graph-dark.png
- docs/architecture/graph-dense.png
- docs/architecture/graph-light.png
- docs/reports/phase-7.md
- services/api/app/api/intelligence.py
- services/api/app/repositories/intelligence.py
- services/api/app/schemas/intelligence.py
- services/api/app/services/intelligence/__init__.py
- services/api/app/services/intelligence/analysis.py
- services/api/app/services/intelligence/graph.py
- services/api/app/services/intelligence/network.py
- services/api/app/services/intelligence/patterns.py
- services/api/app/services/intelligence/runs.py
- services/api/tests/evaluate_intelligence.py
- services/api/tests/intelligence_demo.py
- services/api/tests/test_intelligence.py
- supabase/migrations/20261224000100_intelligence.sql

### Modified

- README.md
- apps/web/e2e/auth.spec.ts
- apps/web/src/features/cases/detail.tsx
- docs/architecture/architecture.mmd
- docs/architecture/architecture.png
- docs/architecture/data-model.md
- docs/architecture/security.md
- services/api/app/main.py
- services/api/app/schemas/document_intelligence/payloads.py
- services/api/app/services/document_intelligence/strategies.py
- services/api/app/services/governance/normalization.py
- services/api/app/services/reconciliation/ingestion.py
- services/api/pyproject.toml
- services/api/tests/local_pipeline.py
- supabase/tests/concurrency.cjs
- supabase/tests/database/governance.test.sql
