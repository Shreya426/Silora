# Repository instructions

## Product and scope
- Product name is Silora. Avoid the former working name in new user-facing material.
- Build a document-to-investigation workflow for Indian MSME B2B disputes. Do not implement excluded integrations or autonomous workflows without an approved scope change.
- Use a modular monolith: Next.js web app, Python FastAPI API, and Supabase PostgreSQL/Auth/private Storage.

## Boundaries
- `apps/web` owns presentation, browser interactions, forms, and typed API client code. It must not contain Groq credentials, service-role keys, document parsing, or privileged database access.
- `services/api` owns authorization, document processing, AI orchestration, deterministic reconciliation, report generation, and persistence. Keep API routes thin and place domain behavior in services.
- `supabase/migrations` is the source of truth for schema, grants, indexes, and RLS. Never rely on dashboard-only production schema changes.
- Keep provider calls behind a backend interface and central configuration. Reconciliation arithmetic and comparisons must be deterministic Python code.

## Security requirements
- Treat every request, identifier, filename, MIME type, extracted value, and model response as untrusted.
- Enforce workspace membership on every backend operation and in PostgreSQL RLS. A UUID is not authorization.
- Enable RLS on every user/workspace-owned table. Policies must derive access from `auth.uid()` and active workspace membership; avoid broad `USING (true)` policies.
- Never expose service-role credentials or Groq API keys to the browser. Use private storage buckets and short-lived signed URLs only after backend authorization.
- Verify Supabase JWTs server-side. For Next.js SSR use `@supabase/ssr`, cookie-based clients, and validate claims with `getUser()`; never authorize from unverified client state.
- Validate file size/type by content and extension, generate storage names, prevent path traversal, and avoid logging document contents or secrets.
- Do not put customer documents, credentials, or real personal data in fixtures, logs, docs, or commits. Use synthetic fixtures.
- Return safe errors; do not leak stack traces, tokens, SQL, or provider responses.

## Coding standards
- TypeScript strict mode; Python type hints and Pydantic request/response models.
- Small modules with explicit responsibilities. Avoid hidden global state; inject clients/configuration.
- Centralize configuration and validate required settings at startup. Keep `.env.example` placeholders only.
- Use parameterized SQL and explicit transaction boundaries. Monetary values use integer minor units or PostgreSQL `numeric`, never binary floating point.
- Every extracted fact stores provenance (document, page/row/span locator, extraction method/version, confidence, and review state). Preserve original extraction when corrected.
- Validate every AI response locally, even when provider strict mode is enabled. Bound input size, timeouts, retries, and concurrency.
- Add migrations for schema changes and update architecture/data-model docs when boundaries change.

## Testing and checks
- Add focused unit tests for reconciliation and authorization boundaries, integration tests for RLS and persistence, and UI tests for critical flows.
- Never weaken or delete a test to make a change pass. Before proposing a change, run relevant lint, type, and test commands and report anything not run. CI should run checks without secrets.

## Documentation and Git
- Keep README setup current; document architecture choices with ADRs when they affect security, cost, or lock-in.
- Use conventional commits (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`) and small reviewable changes.
- Never commit `.env*` except `.env.example`, build output, private documents, or credentials. Review `git diff` before committing.
- Keep Mermaid source editable and update its rendered PNG with architecture changes.
