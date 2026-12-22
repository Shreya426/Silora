# Security design

Supabase Auth is the identity provider. Next.js uses `@supabase/ssr` cookie sessions and verifies users server-side. FastAPI independently validates bearer JWTs and workspace membership. PostgreSQL RLS is defense in depth. Never authorize from a client-provided workspace or object ID alone.

Every tenant table has membership-based RLS. Membership creation and role changes require a constrained trusted API/RPC path; never allow arbitrary self-promotion. Verify policies with separate identities before production.

Storage buckets are private. Generate opaque object names, validate file content and size, process in bounded workers, and return authorized attachments through FastAPI. Deletion across Storage and database must be auditable and retryable.

Frontend receives only Supabase URL and publishable key. Service-role and Groq keys remain backend secrets. Redact tokens, document text, and sensitive filenames from logs. Apply request limits, rate limits, timeouts, bounded retries, and safe errors. Define retention, export, deletion, backup, and incident response before launch.

Residual risks: RLS misconfiguration, provider handling of sensitive content, signed URL exposure until expiry, and OCR/model errors. Obtain consent and review data terms before transmitting customer content to an AI provider. Reports are not legal determinations.

## Implemented trust boundaries

Next.js 16 uses @supabase/ssr per request. Proxy refreshes cookies and returns private no-store headers. The protected layout rechecks getUser online and fetches only the matching profile under the caller session. Server actions validate credentials, use fixed redirects and sign out the local session. Email confirmation returns to login for a fresh password sign-in. Do not cache authenticated HTML or log request bodies. SSR cookies must be accessible to the browser SDK. Use TLS, a restrictive content security policy and XSS defenses before launch.

The API derives issuer /auth/v1 and JWKS /auth/v1/.well-known/jwks.json from the configured origin. Only ES256 and RS256 are accepted. PyJWT checks signatures, key IDs, exact issuer and authenticated audience, time claims, authenticated role and UUID subject. Anonymous sessions fail. Keys cache for five minutes with bounded requests and unknown-key refresh. A revoked session can leave a valid JWT until expiry. Emergency key revocation needs cache invalidation. Use short token lifetimes and online checks for future sensitive actions.

Use Depends(current_user) for identity and Depends(require_workspace("owner","admin")) for privileged workspace routes. Empty role lists still require active membership. Every lookup uses the user's bearer token and publishable key against PostgREST. Missing or invalid identity yields 401, forbidden membership 403 and unavailable authorization 503. RLS applies again to each data statement. Never replace this with a privileged client. Keep silora_private outside exposed schemas. Its definer membership lookup avoids recursive RLS, the profile trigger provisions identities, and the constrained workspace RPC bootstraps ownership. All use empty search paths and qualified relations.

See [table permissions](data-model.md). Denied updates can affect zero rows. Inspect affected row counts. RLS policies combine permissively by default. Audit existing policies and grants before deploying to a shared project.

## Processing authorization

The [Phase 4.2 foundation](document-intelligence-foundation.md) scopes new reads to active members. Caller writes use role-checked enqueue, cancel and review functions. Direct review inserts remain limited to legacy facts. Private lease and publication operations have no authenticated execute grants. No hosted rollout or worker identity is included.

## Storage

Use silora-documents for originals, silora-artifacts for derived objects and silora-reports for versioned reports. Keys are lowercase workspace UUID / case UUID / 32 opaque lowercase hex characters with no spaces or extensions. Active membership and a visible matching case permit metadata listing. Owner/admin can remove only derived objects via Storage remove. Clients cannot insert, overwrite, download or sign objects directly. A future regeneration writes a fresh key. FastAPI authorizes uploads and returns verified originals as attachments. See [storage and access](../investigations.md).

Require a Storage release with operation-aware helpers. Before enabling future signed downloads check caller, current role, case and exact database object mapping, then issue an expiring URL with a short server-controlled lifetime. Never log URLs. Test revocation, bucket privacy, list, signing denial and removal against the real Storage API before launch.

## Worker boundary in 4.3–4.5

See the [operator guide](../document-worker.md). A dedicated NOLOGIN role exposes five scoped database operations in silora_private. The coordinator checks the issued object binding and digest. Its privileged Storage key remains sensitive. The converter receives an allowlisted environment and generated filenames. Isolated Python mode does not enforce host filesystem, network or memory containment. Deploy process-level controls before using customer evidence.

## Evidence review and processing

A signed-in reviewer still requires live membership and an unlocked case. The database locks the document and latest extraction for revision-checked append-only reviews. The browser obtains the original only via the authenticated download route. Staging and production require a private lease-checked Storage broker, non-root Linux and isolated conversion. The Windows development fallback is synthetic-only. [Deployment checks and limitations](../document-intelligence.md) must be completed before customer evidence.


## Governance review

Reviewers and managers can access the private derived snapshots via scoped audited functions. Members retain existing Phase 4 evidence access. Redacted preview and canonical data are separate response models. [Scope and limitations](../reports/phase-5.md).

## Reconciliation

Only active owners, admins and reviewers can read the case projection. Private version rows deny direct access. The API alone constructs a snapshot and invokes the append function with a server credential. Never expose this credential to the browser. Verify role grants, actor propagation, disabled memberships and stale-write behavior on staging before release. Application outcome telemetry cannot observe privileged SQL or independent Storage access. See [closure](../reports/phase-5-closure.md).

Analysis runs and notes inherit restricted evidence handling. The authenticated RPC verifies workspace membership and case scope. The server-only publication function locks membership, case and evidence and validates the current reconciliation digest. Account and branch values are matched inside PostgreSQL and represented by case-local reference IDs. An exported graph is a private copy outside Silora's controls. No external graph service receives customer data.

## Investigation boundary
External case inference is disabled. LangGraph tracing is disabled per invocation. Never enable general prompt logging. Treat reviewer text and exported reports as sensitive. Report downloads are private client-side copies. See [investigation policy](../reports/phase-8.md).

## Diagnostic boundaries
Restrict private error queries to authorized operators. Keep email out of alerts and public dashboards. Route parameters are context only and never prove access. Collect structured logs without raw URLs or query strings. Apply distributed limits at trusted ingress in addition to per-process peer limits. See [release controls](../reports/phase-9.md).
