# Silora investigation notebook

[Browser capture of a synthetic supplier question](../architecture/investigation-answer.png) · [Workflow decision](../decisions/ADR-012-investigation-inference.md)

| Milestone | Local status |
| --- | --- |
| 8.1 | Implemented with synthetic-only Groq adapter. Live provider unverified. |
| 8.2 | Implemented with case-scoped structured retrieval. |
| 8.3 | Implemented with LangGraph and turn-boundary recovery. |
| 8.4 | Five constrained workflows implemented. |
| 8.5 | Canonical rendering and independent source membership checks implemented. |
| 8.6 | Immutable private history and stale detection implemented. |
| 8.7 | Browser notebook, evidence navigation and text reports implemented. |
| 8.8 | Local synthetic evaluation passed. Independent expert assessment and live Groq evaluation remain open. |

## 8.1 Governance
Private reviewer sessions are bound to one case. Production and development case processing are local. Governance local-1 prohibits external case inference. No request flag can override it. The Groq adapter accepts a key into five fixed fictional examples only. It uses the configured reasoning model, JSON mode, 512 completion tokens, an eight-second timeout and no SDK retries. Only a permitted check paired with its supporting S1 or S2 may pass. No free text from a model is evidence.

## 8.2 Retrieval
The authenticated case RPC supplies confirmed normalized inputs, document versions, field IDs and reviewer decisions. Phase 6 replays the ledger. A selected Phase 7 run contributes reviewed identities, rules and edges. Exact invoice references or node labels resolve a subject. Ambiguity requires an explicit selection. Context uses structured amounts, dates, category and row with document and field pointers. No OCR payloads enter prompts.

## 8.3 Workflow
One invocation per turn. Typed routing state carries intent, trace and expansion flag. Evidence stays in the local invocation with tracing disabled. Interpret → plan → fetch → assemble → investigate → verify → render → persist. A trail can expand once into linked records. Recursion limit 14, wall budget 30 seconds plus any in-flight synchronous I/O. Resume from the last committed turn. No mid-node restart or external checkpoint service.

## 8.4 Specializations
Ledger explanations cite the Phase 6 balance and confirmed events. Discrepancies include conflicts, adjustments, returns, charges and resolution flags. A trail expands to bank evidence but matching references stay candidates. Anomaly explanations preserve rule output and baseline. Relationships use the existing confirmed-only shortest path. Shared evidence is explicitly distinguished from a direct subject.

## 8.5 Citation gate
Do not accept free-form model assertions. Canonical projections lock the claim text, classification, source and complete reference set together. Independently check support against the balance and its allocations, candidate or decision, exact rule source set, or confirmed edge. Compare against a fresh projection before publication and reject missing, stale or oversized sources. This protects against substitutions, not errors in the underlying rules. Up to 60 claims, 100 records, 24 KB claim data and 64 KB citations per turn. Case provider token budget is zero.

## 8.6 Continuity
GET and POST /api/v1/workspaces/{workspace_id}/cases/{case_id}/investigations list the last 100 sessions and append a question or reviewer action. GET /{session} reopens up to 100 immutable turns. Each includes the prompt and workflow version, scope, run, review count, answer, trace, source digest and reconciliation version. Reviewer-private history is read under JWT. Backend-only publication rechecks membership, locks case and documents, compares the evidence digest, review count and next sequence. Refresh after ambiguous delivery. Previously committed answers remain historical after a source or decision change.

## 8.7 Notebook
Open Explore relationships, select an analysis if required, then open the investigation notebook. Choose an invoice or node, optionally a path destination, and ask a question. History restores the subject on the same current run. Historical results retain their references with a warning. Report generation refreshes authorization and staleness and produces a private UTF-8 text export. Local copies remain sensitive.

## 8.8 Local evaluation

The [architecture diagram](../architecture/architecture.png) and [inference decision](../decisions/ADR-012-investigation-inference.md) describe the boundaries. The sole new top-level package is LangGraph 1.3.5. Its LangSmith dependency is used to disable tracing. Existing Groq and Pydantic integrations handle transport and contract validation.

### Provider behaviour

The default is local-only. The current integration performs synthetic next-step selection. It does not run a case-specific language model. The notebook answers are produced by deterministic local reasoning. With explicit development configuration SYNTHETIC_REVIEW_GUIDANCE=true, GROQ_API_KEY and GROQ_REASONING_MODEL, startup submits five fixed two-source examples to the model before any case is loaded. No user text, identifier, amount, document, case-specific category or case-triggered request leaves the instance. A timeout permits one retry per packet. JSON must match review-2, stay within 200 characters and report at most 1,024 total tokens per completion. The provider can prioritize alternative follow-up checks. It cannot calculate, adjudicate, generate case prose or access a tool. Each accepted suggestion is linked to the actual deterministic finding locally. The audit keeps scenario, result and available usage separate from the zero case tokens. SDK request construction was tested against a local transport. No live Groq request was made.

### Focal evaluation

The 15 hand-labelled cases in services/api/tests/test_investigation_evaluation.py declare document sets, required answers and claim classes separately from retrieval. The same implementation team authored the fixtures. External expert validation remains outstanding. The table counts document occurrences per question and individual claim-to-record links. Times measure a single Windows run using in-memory source objects and a list sink, excluding SQL, network, OCR and startup inference.

| Workflow | Correct focal answers | Expected documents retrieved | Claims | Citation links | Elapsed range in ms |
| --- | --- | --- | --- | --- | --- |
| Transaction | 4/4 | 5/5 | 9 | 14 | 38.53–103.04 |
| Discrepancy | 2/2 | 5/5 | 9 | 15 | 39.49–47.74 |
| Payment trail | 2/2 | 5/5 | 9 | 15 | 63.26–65.13 |
| Anomaly | 2/2 | 10/10 | 6 | 30 | 42.20–48.04 |
| Relationship | 3/3 | 4/4 | 3 | 4 | 39.05–46.68 |
| Unsupported premise and injection | 2/2 | 0/0 | 0 | 0 | 41.95–44.37 |

All 29 expected document occurrences were retrieved with zero additional documents. Precision and recall were both 29/29. All 78 claim links resolved to permitted evidence and all 36 claims passed the source and canonical rendering checks. Zero unsupported claims were detected by these automated checks. The focal answer and expected document set were complete in 15/15 cases, including four justified abstentions. Both targeted conflict cases were detected, covering incompatible references and potential duplicate counting. This measures reproducible contract checks, not independently judged semantic accuracy. Median elapsed time was 46.17 ms. Nearest-rank p95 was 103.04 ms, the largest observation in this small sample.

Four deliberately constructed SDK responses yielded one accepted decision, one unsupported citation and two malformed outputs. The two-attempt timeout test returned no suggestion. Mock usage values are not actual billed usage. Live provider latency, token use, failure rate and real-world correctness are unknown.

### Checks and reproducibility

- The native Windows FastAPI regression run passed 213 tests in 87.40 seconds. Set SILORA_NATIVE_TESTS to 1 from services/api and use the API virtual environment. A cache-write permission warning did not affect assertions. The initial sandbox run hit a Windows converter cleanup lock. A unique temporary directory resolved the native test setup errors. Use a new empty test directory for any pytest base directory override.
- Ruff passed lint and formatting across 120 files. mypy passed all 100 application files. The API pip dependency check passed.
- Local database replay via node supabase/tests/replay.mjs passed 164 assertions in four suites. PostgreSQL 17.12 via node supabase/tests/concurrency.cjs . --governance verified concurrent separate investigations and a single winning append for competing turns. Negative tests covered forged publication, foreign workspace reads, anonymous API calls, stale versions and immutable history.
- The browser components passed 12 Vitest tests, ESLint, formatting, TypeScript and an optimized local Next.js build. The test environment simulates Supabase Auth, Storage and PostgREST. It uses actual PostgreSQL, FastAPI, the native document worker and a local Next.js instance.
- All 10 Playwright journeys passed in 2.3 minutes with SILORA_LOCAL_PIPELINE=1 and node supabase/tests/concurrency.cjs . --pipeline. The supplier test checked the confirmed two-edge path, the reason for the shared-account finding, citation navigation, original-fields control, reviewer deferral, note persistence, session reopening and exported report. It also asserted that the raw account did not appear in the export.
- Run the evaluation with the API interpreter from services/api using python -m pytest tests/test_investigation_evaluation.py -s. Test expectations are visible in the scenario declarations. Additional tests reject amount and citation substitution, verify the transmitted SDK envelope, handle timeout and malformed responses, and resume after failed validation.

### Database and permissions

Apply the additive 20261225000100_investigations.sql only after the Phase 6 and 7 dependencies in a disposable local database. The private silora_private.investigation_turns table has default-deny RLS, no client grants and an immutable trigger. Authenticated reads require owner, admin or reviewer membership, access to the case and the same actor. The service-only write function rechecks authority and serialization under a lock. No hosted migration was applied. Roll back application access first and preserve all investigation history pending an approved retention procedure.

### Limits and decisions

- Questions use a bounded English intent classifier and exact record names or explicit selections. Ambiguous references require clarification. There is no unrestricted conversational inference. Report text is assembled locally from the approved turn contracts.
- A current Phase 6 reconciliation is required. Choose a current Phase 7 run for graph questions. There is a 2,500-record retrieval ceiling. The existing authorized case services materialize the case before local filtering. Large cases require further paging. A changed source revision or new review makes saved results historical. The session index displays the 100 most recently active investigations.
- No organization-wide sharing is assumed. Reviewers retain their own history. Questions, notes and downloaded files can contain sensitive text. Business approval is required for sharing policy, access purpose, consent, retention, deletion, export controls, processing location, model/provider terms and any customer-data inference.
- Hosted RLS, Auth, Storage, Linux isolation, production readiness and live model performance remain unverified. Phase 9 should measure end-to-end latency and error budgets, validate deployment controls, test backup recovery and establish a human-adjudicated benchmark before broader release. No Phase 9 work was started.

### Files created

- services/api/app/api/investigations.py
- services/api/app/repositories/investigations.py
- services/api/app/services/investigations/__init__.py
- services/api/app/services/investigations/contracts.py
- services/api/app/services/investigations/notebook.py
- services/api/app/services/investigations/provider.py
- services/api/app/services/investigations/reasoning.py
- services/api/app/services/investigations/retrieval.py
- services/api/app/services/investigations/validation.py
- services/api/app/services/investigations/workflow.py
- services/api/tests/test_investigations.py
- services/api/tests/test_investigation_evaluation.py
- supabase/migrations/20261225000100_investigations.sql
- apps/web/src/features/investigations/notebook.tsx
- apps/web/src/features/investigations/notebook.css
- apps/web/src/features/investigations/report.ts
- apps/web/src/features/investigations/report.test.ts
- docs/decisions/ADR-012-investigation-inference.md
- docs/reports/phase-8.md
- docs/architecture/investigation-answer.png

### Files modified

- README.md
- services/api/pyproject.toml
- services/api/app/config.py
- services/api/app/main.py
- services/api/tests/test_auth.py
- services/api/tests/local_pipeline.py
- supabase/tests/concurrency.cjs
- supabase/tests/database/governance.test.sql
- apps/web/src/features/intelligence/panel.tsx
- apps/web/e2e/auth.spec.ts
- docs/architecture/architecture.mmd
- docs/architecture/architecture.png
- docs/architecture/data-model.md
- docs/architecture/security.md
