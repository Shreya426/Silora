# Phase 4 deployment checkpoint

**Decision — hold hosted deployment.** No hosted DDL, runtime login provisioning or production data access is authorized. The [implementation report](../document-intelligence.md) records the original test baseline. This checkpoint changes the third pending migration in place because it has not been deployed. Rebuild disposable databases from scratch. If any target has applied another copy, stop and prepare a forward migration.

## Dependency review

| Order | Dependency and effect | Guard before rollout |
| --- | --- | --- |
| 20261220000100 | Requires Phase 3 workspace membership, composite document keys, review_history, extracted_facts, Auth and private helpers. Adds durable jobs, attempts, versions, decisions, RLS, caller RPCs and private transaction functions. | Check legacy data, lock impact of table alterations and indexes, and existing grants. The replacement provenance constraint is NOT VALID for historical rows. Audit those rows separately. |
| 20261220000200 | Requires the first migration. Adds page metadata and the NOLOGIN coordinator role with five scoped operations including a live-lease input lookup. | Verify role creation rights, role name availability, definer ownership, schema exposure and default privileges. Verify no interactive access to the private functions. |
| 20261220000300 | Requires both earlier migrations and PostgreSQL 15+ invoker views. Adds page-map and replacement triggers, summaries, latest corrections and a separate NOLOGIN broker role. | Verify both roles, all three migration checksums and the REST schema cache. Confirm anonymous and cross-tenant reads fail. |

Use two distinct NOINHERIT runtime logins with separate rotation and no direct table grants, elevated attributes or shared memberships. The coordinator assumes silora_document_worker. The broker assumes silora_storage_broker and has only processing_input among job functions. Each service receives its own WORKER_DATABASE_URL through service-specific secret injection. Keep the private broker socket inaccessible to the converter. A Storage credential still grants broad access within the broker process. Restrict its egress and audit access without recording lease credentials or evidence.

## Release sequence and rollback

1. Before requesting deployment approval, verify the actual Linux image and service accounts, backup and restore rehearsal, privacy decisions and isolated staging results. Compare linked project identity, migration history, database version and dry-run output with the three reviewed files. Stop on drift, unexpected grants or additional changes.
2. Obtain explicit approval for the exact target and migration set. Provisioning logins is a separate privileged operation. Keep enqueue disabled at the gateway and workers stopped. Apply in order, recording each committed version. Stop on the first failure.
3. Validate restrictions with actual login sessions. Test two synthetic tenants, Google and password sessions, revoked membership, direct REST denial, private-object download, lease expiry and correction conflicts. Start one worker for a synthetic canary. Verify original hashes, attempt counts, review history and queue age before enabling wider access.
4. On any unauthorized access, corrupt original, duplicated publication or sustained queue failure, immediately block enqueue and broker access as appropriate, drain or stop workers and disable runtime logins. Revert application traffic to the last compatible version. Preserve evidence, jobs and audit records. Use a forward repair for committed schema changes. Restore a snapshot into a separate environment and reconcile subsequent writes before any cutover. Never drop evidence tables as a rollback step.

## Unresolved verification

- No deployment host was identified. Run kernel-level tests for read denial outside the job directory, network egress denial, socket permissions, CPU, PID, aggregate memory, scratch quota and cleanup after termination. A Windows process test does not establish these properties.
- Verify real hosted tokens, Storage policies and RLS after separately authorized staging setup. Local fixtures cannot attest to live grants, provider settings or backup coverage.
- Retention requires an owner-approved schedule for originals, OCR text, corrections, temporary copies, logs and backups. Test deletion and expiry with holds, backup restoration and tenant offboarding. Immutable records and restrictive foreign keys mean ordinary deletes cannot serve as a purge workflow. No retention period has been assumed.
- Repeat tail latency measurements on an isolated host with warm and cold runs by format. The previous 17-file p95 was the maximum. Test representative privacy-cleared OCR templates and independent annotations before making quality claims.

## Checkpoint results · 19 December 2026

- 106 SQL assertions passed in local replay. The broker could resolve a live lease and could not list documents, claim jobs or publish. 124 pytest checks passed including injected ENOSPC during temporary input creation and cleanup. Ruff, formatting, mypy and both Python dependency checks passed. The existing TestClient deprecation warning remains. No web changes or frontend rerun in this checkpoint.
- Disposable PostgreSQL 17.12 with separate NOINHERIT login sessions passed the populated migration, competing claims and review tests. A synthetic worker exited with os._exit immediately after a committed claim. The broker login resolved the live input, could not assume the coordinator role and lost input access after lease expiry. The restarted worker produced exactly two recorded outcomes, expired then completed. Digital and scanned originals remained byte-identical through review.
- Reproduce from the root in CMD using the local native prerequisites in [the worker guide](../document-worker.md). Run `node supabase/tests/replay.mjs`, then `set SILORA_RECOVERY=1`, `node supabase/tests/concurrency.cjs . --pipeline` and `set SILORA_RECOVERY=`. Leave the other optional pipeline switches unset.
- This exit happened before conversion. A hard kill while scratch files exist, a lost publication acknowledgement, and a real quota-exhausted filesystem remain deployment tests. No target Linux or hosted integration run was performed.
