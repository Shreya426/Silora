# Phase 3 · Investigation workspace

Follow the [Windows setup](../README.md) and [migration guide](supabase.md). Use one root .env. Start the two processes from the repository root in separate terminals with `npm.cmd run dev:api` and `npm.cmd run dev:web`. Open http://localhost:3000/login. Keep the first FRONTEND_ORIGIN entry equal to the address used in the browser.

## Google OAuth

1. In Google Cloud configure Google Auth Platform branding, audience and contact information. For External in Testing, add each permitted Google account under Audience → Test users. Request only basic identity, email and profile scopes.
2. Create a Web application OAuth client. Set the JavaScript origin to http://localhost:3000 for development. Register the exact redirect URI shown by Supabase, typically `https://<project-ref>.supabase.co/auth/v1/callback`.
3. In Supabase Authentication → Providers → Google, enable Google, enter the web client ID and client secret and save. Neither value requires an application environment variable. Keep the secret out of the web project.
4. Under Authentication → URL Configuration, set the site URL for the deployment. Add `http://localhost:3000/auth/callback` to Redirect URLs and allow the exact HTTPS equivalent for each deployed site. Register and log in from the same browser origin. See the [provider guide](https://supabase.com/docs/guides/auth/social-sign-in/auth-google).
5. Test sign-in and cancellation with an allowed account. Verify reload and logout. If unavailable, check the provider is enabled in the same project, its public Auth settings are reachable, and both redirects match. A disabled provider or settings outage disables the button. An enabled flag alone cannot validate the client secret.

Next.js exchanges the authorization code using the SSR PKCE cookie, verifies getUser and redirects to a fixed dashboard path. The verified provider name can fill a blank display name. Email, role claims in user metadata and browser selections confer no workspace permissions. Empty membership lists lead to explicit onboarding. Failed requests offer retry. Password sign-in remains available.

## Responsibilities and API

The web app separates routes in apps/web/src/app, navigation and shared controls in components, features in features/{workspace,cases,documents,activity,dashboard} and typed requests and Supabase clients in lib. FastAPI uses services/api/app/api for routes, schemas for validated contracts, services for rules and repositories for caller-scoped database operations. See [system design](architecture/system-design.md).

Use the /api/v1 prefix and a Supabase bearer token. W below means /workspaces/{workspace_id}. Consult the running API's /docs for schemas, query parameters and multipart fields.

| Method | Resource |
| --- | --- |
| GET | /health, /me, W/membership |
| GET, POST | /workspaces |
| GET, PATCH | W |
| GET | W/members |
| PATCH | W/members/{user_id} |
| GET, POST | W/cases |
| GET, PATCH | W/cases/{case_id} |
| POST | W/cases/{case_id}/archive, W/cases/{case_id}/reopen |
| GET | W/dashboard, W/activity, W/cases/{case_id}/activity |
| GET, POST | W/cases/{case_id}/documents |
| GET | W/documents, W/documents/{document_id}, W/documents/{document_id}/download |

Every workspace operation checks current membership and PostgreSQL RLS. The per-user browser preference selects a context only. Owners manage other roles. Admins manage members and reviewers. Owners and admins edit cases and business details. Members can also create cases and upload. Reviewers have read access to cases and originals. There is no email invitation service.

Business onboarding creates the owner atomically. A validated case receives a workspace reference. Drafts must open first. Resolve before reopening. Archiving retains immutable evidence and locks the case. Updates check the persisted version during the write. Triggers append activity in the same database transaction. The dashboard aggregates current rows, grouping active disputed amounts by currency without exchange-rate conversion.

## Original evidence

FastAPI checks case access, lifecycle, filename, extension, declared type, content and the 25,000,000-byte limit. Supported originals include PDF, DOCX, XLSX, CSV, JPEG and PNG. Format checks do not establish malware safety. A duplicate digest within a case returns a conflict. The server writes a private object first, then attaches metadata under the caller's identity. The database verifies the object binding. A definite rejection triggers compensating cleanup. An ambiguous timeout can leave an orphan. Compare Storage and database records before removing one.

Download checks membership, case, metadata, reconstructed object key and SHA-256 before returning an attachment. No public link is created. The backend Storage adapter alone needs SUPABASE_SECRET_KEY at runtime. Archived files remain available to authorized members. Deletion and automated processing are outside this phase.

## Verification

Run from the repository root after installing dependencies. See [development](development.md) for setup.

```powershell
node supabase/tests/replay.mjs
Push-Location services/api
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m mypy app
Pop-Location
Push-Location apps/web
npm.cmd run lint
npm.cmd run typecheck
npm.cmd test
$env:PLAYWRIGHT_CHANNEL='msedge'
npm.cmd run test:e2e
npm.cmd run build
Pop-Location
```

The SQL replay uses simulated Auth and Storage helpers. Playwright's default suite uses a local provider fixture. For real persistence use a disposable migrated development project, signed-in Supabase CLI, Windows Edge and free ports 3387 and 8387. Stop the isolated Playwright suite first. The following command creates a synthetic confirmed account, exercises the API from Edge and removes its own tagged data. It uses CLI project keys in memory. Check the printed tag for leftover fixtures after an interruption.

```powershell
.\services\api\.venv\Scripts\python.exe scripts/verify_hosted.py --project-ref YOUR_DEV_PROJECT_REF --confirm-test-fixtures
```

Check case changes across reloads, exact downloaded bytes, status filters, amount totals, archived state, switching and logout. For independent identities also follow the [cross-tenant acceptance checks](supabase.md). Email delivery and live Google consent require separate manual checks.
