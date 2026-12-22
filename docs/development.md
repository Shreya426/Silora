# Development checks

Run from the repository root after following the [setup guide](../README.md). The apps have independent dependency trees. Run npm ci separately at the root and in apps/web. The API pyproject pins direct dependencies.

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
