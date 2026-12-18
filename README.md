# Silora

Silora is a transaction intelligence and evidence reconciliation platform for Indian MSME suppliers and accounts teams. This phase runs a placeholder page and two public liveness endpoints. No account, database, container or AI service is required.

## Windows PowerShell quick start

Install Git for Windows, VS Code, Node.js 22.23.5 with npm 10.9.9 and 64-bit Python 3.12 (tested with 3.12.10). Enable the Python launcher during installation. Open a fresh PowerShell window and verify the tools.

```powershell
git --version
code --version
node -v
npm.cmd -v
py -3.12 -V
```

Start each terminal in the Silora folder. Copy commands preserve existing local settings.

### Terminal 1 · API

```powershell
Set-Location services\api
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
python -m uvicorn app.main:app --reload --port 8000
```

If the launcher is missing, replace `py -3.12` with `& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"`. If script execution is restricted, skip activation and use `.\.venv\Scripts\python.exe` in place of `python` for each command. Runtime-only installs use `requirements.txt`.

### Terminal 2 · Web

```powershell
Set-Location apps\web
npm.cmd ci
if (!(Test-Path .env.local)) { Copy-Item .env.example .env.local }
npm.cmd run dev
```

Open [Silora](http://localhost:3000) and follow **Check API health**. Both checks below should return `status=ok` and `service=silora-api`. They do not check third-party services.

```powershell
Invoke-RestMethod http://localhost:8000/health
Invoke-RestMethod http://localhost:8000/api/v1/health
```

After setup, run `npm.cmd run dev:api` and `npm.cmd run dev:web` from the root in separate terminals. Stop each with Ctrl+C.

## Configuration

No variables require manual entry locally. The root .env.example is a reference. Each app reads its own file. Restart after edits.

- Next.js loads .env.local. NEXT_PUBLIC_API_URL defaults to http://localhost:8000. Leave NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY blank until integration. All NEXT_PUBLIC_ values are public.
- Pydantic Settings reads services/api/.env from the API working directory. APP_ENV defaults to development, APP_NAME to Silora API, API_V1_PREFIX to /api/v1 and FRONTEND_ORIGIN to http://localhost:3000. Use comma-separated HTTP(S) origins without paths. Match the exact web port and hostname.
- SUPABASE_URL, SUPABASE_ANON_KEY, SUPABASE_SERVICE_ROLE_KEY, GROQ_API_KEY and GROQ_MODEL can stay blank. Keep privileged keys exclusively on the server. Never commit local environment files.

## Repository and roadmap

- `apps/web/src/app` holds the App Router shell. Future screens cover dashboard, cases, documents, transactions, reconciliation, evidence graphs, AI investigations, reports and workspace settings. Shared presentation helpers live in `src/lib`. Use `src/components/ui` for shadcn components.
- `services/api/app/api` holds HTTP routes. Future services own workspace authorization, document processing with provenance, deterministic reconciliation, bounded AI orchestration, human review, reporting and persistence.
- `supabase/migrations` contains existing schema work for PostgreSQL, RLS and private storage. Local startup does not apply it.
- See [developer checks and OCR](docs/development.md), [system design](docs/architecture/system-design.md) and [technology decisions](docs/decisions/ADR-001-technology-stack.md) for the broader design.
