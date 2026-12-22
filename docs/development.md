# Local development

Run commands from the repository root unless a section specifies otherwise. Use Node.js 22, npm and Python 3.12. The root npm project provides local database tooling. The web project has its own lockfile.

## Install and configure

```sh
npm ci
npm --prefix apps/web ci
```

Create a local `.env` from the [root template](../.env.example) only if it does not already exist. Keep it out of version control. For the local API and web app use `APP_ENV=development`, `NEXT_PUBLIC_API_URL=http://localhost:8000` and `FRONTEND_ORIGIN=http://localhost:3000`. The API client supplies `/api/v1`.

Follow [Supabase setup](supabase.md) for local database prerequisites, migrations and signing keys. Set both Supabase URL variables to the same project and both publishable key variables to its publishable key. Reserve the secret key for authorized server operations. Configure the exact browser callback at `http://localhost:3000/auth/callback` for [Google sign-in](investigations.md). Restart the web and API processes after configuration changes.

## Start the API

In the first terminal, use the following commands on macOS or Linux.

```sh
cd services/api
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install ".[worker,dev]"
python -m uvicorn app.main:app --reload --no-access-log
```

For Windows PowerShell, activation is optional when using the interpreter directly.

```powershell
Set-Location services\api
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install ".[worker,dev]"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --no-access-log
```

The development install includes the worker extra and a versioned English model wheel from GitHub. The API-only install is `python -m pip install .`. Check `http://localhost:8000/health` for liveness. Readiness depends on configured services.

## Start the web app and processing

In a second terminal, run `npm run dev:web` at the repository root. Open `http://localhost:3000`. Use a local test account. The fictional study is read-only and separate from business records.

For document processing, follow the [worker runbook](document-worker.md) to install native tools and the isolated converter. Use a dedicated local database identity. From `services/api` with the worker environment active run `python -m app.workers.run_processing`. The API does not start this process automatically. For staging or production follow [the broker and isolation requirements](railway.md).

## Verification

The following examples use PowerShell. On other systems use `npm` and the activated environment’s `python`. Run database replay from the repository root with `node supabase/tests/replay.mjs`. Set `SILORA_NATIVE_TESTS=1` only with the converter interpreter and OCR tools configured.

## Web

```powershell
Set-Location apps\web
npm.cmd run lint
npm.cmd run typecheck
npm.cmd run format:check
npm.cmd test
$env:PLAYWRIGHT_CHANNEL = "msedge"
npm.cmd run test:e2e
```

Playwright starts a separate Next.js instance at 127.0.0.1:3301 with synthetic Auth on port 55439. Keep both ports free. It never uses hosted credentials. Without Edge, remove the channel override and install Chromium with `npx.cmd playwright install chromium`. Run `npm.cmd run format` to apply Prettier. Add UI components from this directory with `npx.cmd shadcn add button` when needed.

## API

```powershell
Set-Location services\api
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy app
.\.venv\Scripts\python.exe -m pytest
```

## Optional OCR installation

The isolated converter invokes Tesseract directly. For local OCR, install the Windows Tesseract executable separately, select the language data you need and add its installation directory to your user PATH. Open a new PowerShell and run:

```powershell
winget search Tesseract
# If the UB Mannheim package is available
winget install --id UB-Mannheim.TesseractOCR -e
$env:Path += ";C:\Program Files\Tesseract-OCR"
tesseract --version
tesseract --list-langs
```

The PATH command affects only the current shell. See the [worker runbook](document-worker.md) for the converter environment and native tests. No parser runs during startup.

See [Phase 3 verification](investigations.md#verification) for SQL replay, browser authentication and the hosted synthetic journey.
