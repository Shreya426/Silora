# Data model

See [Phase 4.2 processing tables and versioned review history](document-intelligence-foundation.md) for the locally verified migration. The following table describes the Phase 3 baseline.

The initial migration is historical. Apply the entire ordered chain. The tenant migration renames workspace_members and fact_review_events in place. Existing viewers become inactive members pending owner review. Each row has a UUID primary key, creation time and a trigger-maintained update time. A workspace is its own tenant. Profiles are private to one Auth user. Every other row carries workspace_id.

| Relation | Meaning and links | Authenticated access |
| --- | --- | --- |
| profiles | One per auth.users identity, created by trigger and backfilled | Self read and display-name change |
| workspaces | Tenant, creator FK to Auth | Active members read. Atomic create_workspace RPC adds owner. Owner/admin edit business details. open_workspace creates the business and owner atomically |
| workspace_memberships | Unique user/workspace pair, role and active flag | Active members read roster. Owner manages nonowners. Admin manages members and reviewers. No self edits |
| cases | Investigation root, creator FK, INR default | Active members read. Member, admin or owner insert as themselves. Owner/admin edit non-key fields |
| documents | Case, uploader, hash, storage key and original filename | Active members read. Owner, admin and member can attach a verified existing object to an active case. Originals are immutable |
| transactions | Case, exact numeric amount and currency. revises_id references one predecessor in the same case | Tenant read only. Future trusted append records actor and reason. One successor per predecessor |
| extracted_facts | Same-case document and optional transaction, raw/normalized values, locator, method/version and confidence | Tenant read only. Evidence status is independent of review state |
| evidence_links | Same-case fact or discrepancy with optional document and source locator | Tenant read only |
| discrepancies | Case rule result, severity, status and detection time | Tenant read only |
| timeline_events | Case chronology and optional actor | Tenant read only |
| investigation_reports | Unique case version, hash and private object key | Tenant read only |
| review_history | Append-only fact decision with actor and revised value | Active members read. Reviewer, admin or owner append as themselves. Original extraction remains intact |

The ordered history is authoritative for corrections. No client may replace raw values or mutate prior reviews. Future processing must construct original and revised transactions in separate trusted writes and reject cyclic imports. No processing service exists yet.

Composite FKs enforce tenant and case identity. Indexes cover membership lookup in both directions, case chronology, document/fact joins, evidence and revisions. Column grants prevent reassignment of parents, actors or tenant identifiers.

## Investigation lifecycle

The artifact scope migration qualifies Storage object names in policy subqueries. The investigation migration extends business details and case fields, constrains references and status transitions, and records activity through database triggers. The roster checks active membership. Dashboard amounts use exact database numerics grouped by currency. Archived cases reject further edits and uploads.

## Retention and upgrades

Use archive status and deletion markers until a retention schedule and legal-hold procedure are approved. Hard deletion of a case or workspace cascades in the historical schema and is denied to app roles. Auth deletion cascades profiles and memberships but attribution references may block deletion. Resolve attribution and ownership before account removal. Storage bytes require independent audited cleanup and backup drills.

Before upgrading a populated database, inspect owner cardinality, orphan workspaces, legacy viewer access, case references and existing object names. Duplicate owners or inconsistent references stop migration. NOT VALID constraints enforce new writes while older paths, hashes, provenance and corrections need a separate audit and VALIDATE CONSTRAINT migration. Preserve original values during remediation. See the [investigation workflow](../investigations.md) for upload checks, role boundaries and verification.

## Local processing extension

The [worker migration](../../supabase/migrations/20261220000200_document_worker.sql) adds extraction_processing_metadata with a scoped FK, one row per version, page count, ordered page methods and classification method. Metadata publication shares the transaction with the original 4.2 publication function. Caller access is read-only under workspace RLS. The private role has no direct document-table grant.

## Review integrity

Migration 20261220000300 adds no tables. The page map validates the publication within its transaction. The replacement trigger validates direct RPC writes. The current_field_reviews invoker view selects the highest correction revision per fact under RLS. document_summaries resolves the latest job and publication independently for up to 15 authorized documents. Engine and normalization identifiers are optional locator attributes to preserve older rows. See [review contracts](../document-intelligence.md).


## Governance

The [Phase 5 migration and contract](../reports/phase-5.md) add private version-bound reports, indexed entity observations, append-only entity decisions and access events. No original evidence or Phase 4 fact is rewritten.

## Corrected reports and reconciliation

Correction leases bind a private, ephemeral ticket to an extraction revision. Append-only corrected reports reference the exact review history row. The existing machine report and entity observations remain immutable. Case reconciliation versions bind workspace, case, reviewer, request UUID, source digest, command and result snapshot. Records use extraction plus row identity with links to source fact IDs. See [decision and data flow](reconciliation.md).

## Analysis runs and finding reviews

Private analysis_runs binds each immutable analytical snapshot to a case reconciliation version, digest and window. Its observation, metrics, relationship, indicator and provenance collections are typed by the API. A review references the run and finding ID with a monotonically checked prior count. Only active reviewer roles may read current results or append reviews. Earlier runs remain stored after invalidation. See [Phase 7](../reports/phase-7.md).

## Investigation turns
Private append-only investigation_turns are keyed by workspace, case, actor, session and sequence. Composite reconciliation references, analysis ID and decision count bind each answer to a snapshot. Only the service publication function can append. The authenticated history function requires an active reviewer in the same case and filters on auth.uid().

## Operations
The private application_errors table is keyed by reference_id. The backend-only record_application_error RPC resolves confirmed email from auth.users. Failed, retried and expired attempts use the attempt UUID. No client table grants. The processing_health view reports due work, leases and recent failures. dashboard_overview uses caller privileges and existing RLS. See ADR-013.
