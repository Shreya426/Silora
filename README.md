# Silora

[Railway service setup, environment boundaries and worker prerequisites](docs/railway.md)

Silora is a transaction intelligence and evidence reconciliation platform for Indian MSME suppliers and accounts teams. [Phase 3](docs/investigations.md) adds business onboarding, cases, private evidence, activity and dashboard totals. The public page and health routes still run without Supabase. Follow the [Supabase setup guide](docs/supabase.md) before using authentication.

## Repository guide

[Project map](docs/project-structure.md) Â· [Architecture and commands](docs/architecture/repository-organization.md) Â· [Worker setup](docs/document-worker.md)

Next.js and TypeScript serve the interface. FastAPI owns the domain services. A separate worker processes documents against Supabase PostgreSQL and private Storage. Run `npm ci` at the root for local database tooling, independently of the web install.

## Windows PowerShell quick start

Install Git for Windows, VS Code, Node.js 22.23.5 with npm 10.9.9 and 64-bit Python 3.12 (tested with 3.12.10). Enable the Python launcher during installation. Open a fresh PowerShell window and verify the tools.

```powershell
git --version
code --version
node -v
npm.cmd -v
py -3.12 -V
```

Start each terminal in the Silora folder. Use a single .env at the repository root. For a fresh checkout only, create it once from .env.example before changing directories.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

### Terminal 1 Â· API

For an existing installation, run `npm run dev:api` from the Silora root in Command Prompt. It selects the API virtual environment automatically. To run Uvicorn directly from the root with that environment activated, use

```cmd
python -m uvicorn app.main:app --app-dir services\api --reload --reload-dir services\api\app --port 8000 --no-access-log
```

For first-time setup in PowerShell, change into the API folder before starting Uvicorn.

```powershell
Set-Location services\api
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install ".[worker,dev]"
python -m uvicorn app.main:app --reload --port 8000
```

If the launcher is missing, replace `py -3.12` with `& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"`. If script execution is restricted, skip activation and use `.\.venv\Scripts\python.exe` in place of `python` for each command. Runtime-only installs use `python -m pip install .`.

### Terminal 2 Â· Web

```powershell
Set-Location apps\web
npm.cmd ci
npm.cmd run dev
```

Open [Silora](http://localhost:3000) and follow **Check API health**. Both checks below should return `status=ok` and `service=silora-api`. They do not check third-party services.

```powershell
Invoke-RestMethod http://localhost:8000/health
Invoke-RestMethod http://localhost:8000/api/v1/health
```

After setup, run `npm.cmd run dev:api` and `npm.cmd run dev:web` from the root in separate terminals. Stop each with Ctrl+C.

## Configuration

For authentication set the URL and publishable key for the same project in both apps. Both processes use the root .env. Shell variables take precedence. Restart after edits.

- The web npm scripts preload the three approved NEXT_PUBLIC_ settings and server-only FRONTEND_ORIGIN before Next.js starts. Rebuild after changing public values in production. NEXT_PUBLIC_API_URL defaults to http://localhost:8000. Set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY together. All NEXT_PUBLIC_ values are public.
- Pydantic Settings resolves the root .env relative to the API source file. APP_ENV defaults to development, APP_NAME to Silora API, API_V1_PREFIX to /api/v1 and FRONTEND_ORIGIN to http://localhost:3000. Use comma-separated HTTP(S) origins without paths. Match the exact web port and hostname.
- Set SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY together. Both are mandatory for staging and production. SUPABASE_JWKS_URL is optional and must match the project signing endpoint. FastAPI requires SUPABASE_SECRET_KEY for private file transfers. Set `GROQ_EXTRACTION_MODEL=openai/gpt-oss-20b` for extraction and `GROQ_REASONING_MODEL=openai/gpt-oss-120b` for reasoning. These independent API settings replace `GROQ_MODEL`. No inference runs in this phase. Keep privileged keys exclusively on the server. Never commit local environment files.

## Repository and roadmap

- `apps/web/src/app` holds the App Router shell. Current screens include dashboard, cases, documents and settings. Planned features include transactions, reconciliation, evidence graphs, AI investigations, and reports. Shared presentation helpers live in `src/lib`. Use `src/components/ui` for shadcn components.
- `services/api/app/api` holds HTTP routes. Services enforce workspace authorization and original file access. Future services cover document processing with provenance, deterministic reconciliation, bounded AI orchestration, human review, reporting and persistence.
- `supabase/migrations` contains the versioned schema and access policies for PostgreSQL, RLS and private storage. Local startup does not apply it.
- See [developer checks and OCR](docs/development.md), [system design](docs/architecture/system-design.md) and [technology decisions](docs/decisions/ADR-001-technology-stack.md) for the broader design.


## Phase 3 review

Visit /register, confirm your email, then use /login and /dashboard. GET /api/v1/me and GET /api/v1/workspaces/{workspace_id}/membership require a Supabase bearer access token. No real workspace is automatically provisioned.

[Technology selection](docs/architecture/technology-stack.md) Â· [Data model](docs/architecture/data-model.md) Â· [Authentication, authorization and Storage](docs/architecture/security.md) Â· [Database setup and tests](docs/supabase.md) Â· [Decisions](docs/decisions/)

## Local document processing Â· Phase 4.3â€“4.5

See the [worker setup, verification results and limits](docs/document-worker.md). Processing is an explicit API operation. The worker runs separately and requires a dedicated database login. The two Phase 4 migrations remain local. Phase 3 uploads and downloads run independently.

## Phase 4 Â· Processing and review

See the [implementation report and deployment gate](docs/document-intelligence.md). Start the web app and API with the existing root commands. Processing additionally requires all three ordered document migrations and a separate [worker](docs/document-worker.md) with a restricted database login. From services/api run `python -m app.workers.run_processing` in its environment. Upload a synthetic document in an open case, choose Process document and open Review when a version appears. The hosted schema has not been upgraded by this batch.


## Phase 5 Â· Local data governance

See [governance setup and verification](docs/reports/phase-5.md). Install the updated worker dependencies before using the pending local governance migration, after the three Phase 4 migrations. In Review, authorized reviewers can inspect Privacy and Standardization. The protected preview is for internal use only. Hosted rollout remains deferred.

### Local reconciliation

After applying all migrations in order to a disposable local database, start the API, web app and document worker using the existing setup. Sign in as an owner, admin or reviewer. In a case, process evidence and confirm the latest extraction. After corrections allow the worker to regenerate Standardization. Open **Review transactions**, start a version and inspect Comparisons. Only explicit confirmed allocations affect balances. See [Phase 6](docs/reports/phase-6.md) for limitations. No new environment variables are required.

### Financial intelligence

Install the pinned API requirements including NetworkX. Use only a disposable local database for the pending migrations. In an open case, confirm extractions, start reconciliation and allocate supported payments. Choose **Explore relationships**, set a date range and select **Analyse period**. Open Findings to inspect rule inputs and evidence. The graph uses actual case data and never inserts demo records. See [Phase 7](docs/reports/phase-7.md).

### Investigation notebook
Install the updated API requirements, replay local migrations in order and start a current case reconciliation. Under Explore relationships open a period for graph questions, then open the investigation notebook. No provider key is required for local evidence queries. See [Phase 8](docs/reports/phase-8.md) for the synthetic integration, permissions and limitations.

## Operational checks
Use GET /health for liveness and GET /ready for API configuration and database readiness. Apply the reviewed operations migration with its dependencies before rolling out the dashboard change. See the [release review and support query](docs/reports/phase-9.md) and [read-only database checks](supabase/operations/health.sql). Hosted rollout remains gated.
