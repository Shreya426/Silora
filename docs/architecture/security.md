# Security design

Supabase Auth is the identity provider. Next.js uses `@supabase/ssr` cookie sessions and verifies users server-side. FastAPI independently validates bearer JWTs and workspace membership. PostgreSQL RLS is defense in depth. Never authorize from a client-provided workspace or object ID alone.

Every tenant table has membership-based RLS. Membership creation and role changes require a constrained trusted API/RPC path; never allow arbitrary self-promotion. Verify policies with separate identities before production.

Storage buckets are private. Generate opaque object names, validate file content and size, process in bounded workers, and issue short-lived signed links only after backend authorization. Deletion across Storage and database must be auditable and retryable.

Frontend receives only Supabase URL and publishable key. Service-role and Groq keys remain backend secrets. Redact tokens, document text, and sensitive filenames from logs. Apply request limits, rate limits, timeouts, bounded retries, and safe errors. Define retention, export, deletion, backup, and incident response before launch.

Residual risks: RLS misconfiguration, provider handling of sensitive content, signed URL exposure until expiry, and OCR/model errors. Obtain consent and review data terms before transmitting customer content to an AI provider. Reports are not legal determinations.
