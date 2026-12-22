# Silora release review
## Audit and baseline
Scope covers Next SSR and OAuth, workspace and case access, private originals, conversion, governance, reconciliation, graph, investigations and reporting. Phase 8 live Groq and independent review are separate open gates. No release authorization is implied.

Prior local checks covered 213 native Python tests, 164 database assertions, 12 frontend tests and 10 journeys. Existing local document library readiness was 1,778 ms in a development browser run. The previous in-memory investigation median was 46.17 ms. Neither measures hosted service performance.

Initial high-priority findings include potential error disclosure through arbitrary response detail, no durable exception correlation, per-request HTTP client setup, sequential dashboard calls, and eagerly loaded optional workspaces. Other gaps include navigation marked coming soon, missing readiness checks, limited worker diagnostics, no live alert destination, and deferred hosted controls.

## Decision on 20 December 2026

**Hold production release.** Local synthetic checks support continued staging preparation. No hosted migration, live customer-data transfer, production configuration inspection or retention policy change was performed.

## Support workflow

After an approved migration, use the SQL editor with an authorized operator account. Match the reference shown by the UI to reference_id. Restrict access to these results. For aggregate monitoring run [health.sql](../../supabase/operations/health.sql) instead.

~~~sql
select occurred_at, user_email, source, operation, module_name, function_name,
       line_number, error_type, error_code, error_statement, http_status,
       duration_ms, reference_id, workspace_id, case_id, job_id
from silora_private.application_errors
order by occurred_at desc limit 50;
~~~

PostgreSQL resolves confirmed email at write time. Anonymous, unconfirmed and system events may lack email. The statement records a safe category, class and function. Raw messages can contain SQL, document text and credentials. Browser render failures identify the boundary and worker failures the processing stage, without a Python throw site. A network failure before the API receives the request cannot produce an API row. Request identifiers and supplied context do not authorize access.

The writer holds 256 events per process, reserving the last 64 for server failures. It retries transient delivery once with the same UUID, then reports loss through structured logs. Shutdown allows four seconds to drain. Do not rely on this queue for financial audit or guaranteed delivery. Failed worker attempts have a separate database trigger. Collection of email requires approved access and retention controls before deployment.

## Measurements

Dashboard benchmark using services/api/tests/benchmark_dashboard.py, FastAPI with synthetic identity, loopback HTTP and 20 ms upstream delay. Values are milliseconds. The six-client test includes 36 calls and the sequential test 12. Small-sample high percentiles approach the maximum.

| Scenario | Before | After |
| --- | --- | --- |
| Cold | 4371 | 321 |
| Sequential p50 / p95 / p99 | 5035 / 6017 / 6017 | 71 / 88 / 88 |
| Six clients p50 / p95 / p99 | 4835 / 7903 / 7909 | 142 / 240 / 281 |
| Document library first load | 4517 | 1945 |
| Five reloads median | 2373 | 1147 |

The loopback result reflects client construction and round trips against a small stub. A restored small PostgreSQL fixture took about 16 ms for a dashboard query. Neither predicts hosted latency. Edge mobile development reloads measured 1147, 3269, 1012, 1252 and 970 ms. One earlier retest had a 2251 ms median. The final lab run recorded LCP 876 ms, CLS 0.0019, longest observed interaction 64 ms and process action 121 ms. One paint sample was missing. Interaction timing is not field INP. Cold dev compilation, machine contention and synthetic sessions limit comparisons. Test production bundles with representative documents, dense graphs and realistic user concurrency before accepting targets.

## Issue register and verification

| Gate and severity | Cause | Change or required action | Regression evidence and disposition |
| --- | --- | --- | --- |
| 9.1 Medium | Placeholder navigation and disconnected case tools | Route tools through case selection, add refresh and aggregate dashboard JSON export | Optimized build and case journeys pass. Broader analytics, search and every role combination still need product sign-off |
| 9.2 High | Arbitrary error detail could escape and failures lacked a durable reference | Controlled API and UI messages, request UUID, private diagnostics, confirmed email lookup | Operations tests, SQL permissions and browser reference retry pass locally |
| 9.2 Medium | A generic conflict replacement hid the next review step | Restore only approved conflict guidance | Mobile stale-review test failed before correction and passed after |
| 9.3 High | Repeated document grouping and eager optional code | Single grouping pass and lazy review, graph and reconciliation panels | Browser samples above. Slow outlier, field vitals and large tables remain open |
| 9.4 High | Per-operation connections and sequential dashboard reads | Reuse transport with isolated cookies and headers, combine reads under caller RLS | Session isolation test, dashboard SQL checks and benchmark above. Production saturation unknown |
| 9.5 High | Missing framing controls and local burst limits | Security headers, body limits and peer budgets | Negative API and RLS tests plus local 429 check. Distributed abuse and hosted security review open |
| 9.6 High | Blocking investigation persistence and analysis could occupy the event loop | Await orchestration, bound analysis concurrency and offload blocking calls, including failure persistence. FastAPI runs sync routes in its thread pool | Static checks and investigation regression suite. Cancellation cannot stop an already running thread |
| 9.7 High | Worker failures and delivery loss were difficult to detect | Attempt trigger, queue view, request timing, readiness and fallback error events | SQL trigger checks and simulated retry and failed delivery. No live alert destination verified |
| 9.8 High | Races and restore drift could alter decisions | Exercise competing writers, replay and database clone fingerprint comparisons | Local PostgreSQL 17.12 preserved decisions, ledger, investigation history and hashes. Actual object restore and disaster recovery open |
| 9.9 High | Local substitutes cannot prove deployed behavior | Exercise real API, browser, worker, converter and PostgreSQL with simulated Auth, Storage and PostgREST | Eleven browser journeys passed locally. Staging, outage matrix and representative volume pending |
| 9.10 Critical release gate | Target deployment controls unverified | Complete checklist below with operator approval | No production release or hosted changes |

## Security and operational checklist

- Treat browser identifiers, document bytes, embedded instructions and model output as hostile. Test ID substitution with two unrelated tenants and a revoked member across API, RPC and private file access. Recheck JWT expiry, Google cancellation, callback destinations, cookie attributes, CSRF protection, origin configuration and session revocation against hosted Auth.
- Review parameter binding, definer search paths, least-privilege worker and broker identities, signed URL expiry, upload content checks, path containment, HTML rendering and outbound URL restrictions. Framing restrictions alone do not prevent script injection. Verify Linux converter isolation, restricted egress, disk exhaustion, forced termination, restart and lease recovery under the actual runtime.
- Local production npm audit returned zero advisories. PyPI release metadata listed no active advisories for 28 exact requirements pins. These checks exclude a complete transitive Python, native binary and image assessment. Require independent review and resolution of critical and high findings before release.
- Collect silora.access JSON at INFO. Compute per-operation request count, 5xx fraction and p50/p95/p99 from status and duration_ms. Monitor diagnostic_queue_full, diagnostic_write_failed, diagnostic_shutdown_timeout and worker_diagnostic_unavailable separately. Avoid raw proxy URLs, tokens and high-cardinality identity labels. Monitor provider failures, connection saturation, due queue age, expired leases and worker throughput. GET /health checks the process. GET /ready checks configured credentials and an RPC for required tables. Probe Storage, worker and provider separately.
- Configure a trusted proxy and shared gateway limits. Local limits are per process and peer, 360 reads and 90 writes per minute for covered methods. Test NAT scenarios and prevent spoofed forwarding headers. Agree service objectives, page owners on delivery loss and sustained readiness failures, then simulate loss and verify acknowledgement. Alert routing and thresholds remain unverified.

## Controlled release and recovery

1. Obtain approval for email access, retention, deletion, consent and purpose restrictions. Close Phase 8 live synthetic provider evaluation, reasoning coverage and independent acceptance separately. Keep unapproved evidence out of external prompts.
2. Inventory deployed versions and grants, compare migration history, review the ordered SQL plan and rehearse on disposable staging. Verify secret injection and key rotation outside source control. Record release identifiers and agreed recovery time and recovery point objectives.
3. Back up PostgreSQL and private objects at a consistent checkpoint. Restore into an isolated environment. Compare object hashes, ownership, grants, evidence locators, confirmed allocations, review history and investigation references. A database clone cannot validate object backups.
4. Obtain explicit migration approval before hosted application. Drain writers and workers, apply reviewed migrations in order, verify private schema access, readiness, two-tenant journeys, duplicate submissions and observed alerts. Deploy compatible API and workers before the web client. Canary with synthetic records and stop on unexplained drift or cross-tenant access.
5. On failure stop writes and worker claims, preserve incident references, revert compatible application artifacts and leave additive schema intact. For incompatible changes use a reviewed forward repair or restore to an isolated target, reconcile post-checkpoint changes and validate all hashes and decisions before approved cutover. Never blindly replay confirmed decisions or drop audit history.

## Verification record

- The native browser pipeline finished all 11 journeys in 2.9 minutes on the final rerun. A rejected allocation was independently queried in the disposable database after shutdown. Its 422 row matched the synthetic user ID and confirmed email, with a function, positive source line, statement, reference and timestamp. This check uses an injected synthetic identity and a real PostgreSQL RPC. It does not establish hosted Google authentication.
- Medium severity regression during 9.2 testing. Standalone middleware assumed a configured diagnostic sink and interrupted denied responses. Added sanitized fallback logging. The denied-access privacy regression and four operations tests passed after repair.
- Medium severity intermittent 9.9 issue. One concurrent build, OCR and browser run remained on login until the reference assertion timed out. An isolated rerun passed without relaxing the assertion. Root cause unconfirmed. Keep cold authentication timing under observation.
- Local SQL replay passed 175 assertions. Concurrency checks covered enqueue deduplication, competing claims, simultaneous review and projection ownership. Local frontend verification passed 14 Vitest tests, formatting, lint, type checking and an optimized Next.js build. Python lint, formatting and type checks passed. Git diff whitespace check passed.
- Reproduction entry points include services/api/tests/benchmark_dashboard.py, supabase/tests/replay.mjs, supabase/tests/concurrency.cjs with --pipeline and apps/web/e2e/auth.spec.ts. Use isolated synthetic test configuration. Run native OCR and browser jobs serially when collecting timings.
- Final full native Python run passed all 217 tests in 80.08 seconds, including the previously failing denied-access audit.
