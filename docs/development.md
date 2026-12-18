# Development checks

Run from the repository root after following the [setup guide](../README.md). The apps have independent dependency trees. npm ci uses the web lockfile. The API requirements pin the tested direct dependencies.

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

Playwright starts Next.js or reuses localhost:3000. Without Edge, remove the channel override and install Chromium with `npx.cmd playwright install chromium`. Run `npm.cmd run format` to apply Prettier. Add UI components from this directory with `npx.cmd shadcn add button` when needed.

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

The Python requirements install pytesseract, a wrapper. For future OCR work, install the Windows Tesseract executable separately, select the language data you need and add its installation directory to your user PATH. Open a new PowerShell and run:

```powershell
winget search Tesseract
# If the UB Mannheim package is available
winget install --id UB-Mannheim.TesseractOCR -e
$env:Path += ";C:\Program Files\Tesseract-OCR"
tesseract --version
tesseract --list-langs
```

The PATH command affects only the current shell. PDF dependencies are PyMuPDF and pdfplumber. DOCX uses python-docx, Excel uses openpyxl and CSV uses Python's built-in csv module. No parser runs during startup.

