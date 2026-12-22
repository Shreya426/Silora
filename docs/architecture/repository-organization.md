# Repository organization

Silora is a modular monolith. Next.js renders the interface. FastAPI enforces authorization and orchestrates business operations. The worker reuses backend code in a separate process so conversion cannot block request handling.

## Installation boundaries

Run `npm ci` at the root for PGlite and Supabase tooling and again in `apps/web` for Next.js. Each directory owns a separate npm project and lockfile. Root shortcuts delegate through `--prefix`. There is no npm workspace.

From `services/api`, use Python 3.12 and a fresh virtual environment for each deployment role.

| Role | Command |
| --- | --- |
| API | `python -m pip install .` |
| Processing worker | `python -m pip install ".[worker]"` |
| Development and tests | `python -m pip install ".[worker,dev]"` |
| Converter only | In its own environment, run `python -m pip install "pip>=25.1"` then `python -m pip install --group converter` |

The project pins direct versions. Transitive Python dependencies can still vary. The worker extra includes the versioned English model wheel. PyMuPDF creates test documents. The converter group installs independently to exclude API clients and worker credentials. Pillow is pinned in both isolated environments because upload validation and native decoding both use it. Install Tesseract and its English data separately. See the [worker runbook](../document-worker.md) for the interpreter, broker and process limits.

## Code and configuration

Use one local root template, `.env.example`. Inject deployment settings per process. The web loader forwards only the public API URL, Supabase URL and publishable key plus server-only FRONTEND_ORIGIN. Keep secrets out of NEXT_PUBLIC_ variables. The browser uses session tokens for transport. The server verifies identity. Validate API origins in `lib/env.ts` and auth settings in `lib/supabase/config.ts`.

Keep routes and layouts in `src/app`, shared visual elements in `components` and domain-specific hooks, types, styles and views in `features/<domain>`. Use `lib/api/client.ts` for workspace requests and `session.ts` for the browser token and expiry redirect. Server handlers retain their cookie-based client. Use kebab-case filenames, PascalCase components and use-prefixed hooks.

Backend settings live in `app/config.py`. Development supports health-only startup. Staging and production require Supabase configuration. The worker needs a dedicated database identity and a private storage socket in deployment. Keep privileged Storage access in the broker. Never pass provider secrets into conversion.

In `app/api`, dependencies.py owns shared workspace roles and private response headers. Authentication stays in auth.py. Routes bind typed schemas to services. Repositories implement persistence. Keep document intelligence, governance, reconciliation, intelligence and investigations within their service packages. Native conversion belongs in integrations/document_engines. Use snake_case modules, PascalCase models and test_*.py for pytest discovery.

## Local checks and deployment

From the API directory with the development environment activated, run

```sh
python -m ruff check app tests
python -m ruff format --check app tests
python -m mypy app
python -m pytest -q
python -m uvicorn app.main:app --no-access-log
```

Check GET /health for liveness and /ready for dependency readiness. In a separately configured terminal run `python -m app.workers.run_processing`. Use `pytest -k processing_worker` for worker tests and `pytest -k auth` for authorization. Enable SILORA_NATIVE_TESTS=1 only with the isolated engines installed. Benchmark and evaluation scripts under tests are explicit runs outside pytest discovery.

From apps/web run `npm run dev` locally. Before deployment run `npm test`, `npm run lint`, `npm run typecheck`, `npm run format:check`, `npm run build` and `npm run test:e2e`. Use `npm start` for the built server. Vitest tests sit beside their source. Playwright uses a separate loopback server and synthetic authentication.

From the root run `node supabase/tests/replay.mjs`. The local bootstrap simulates Supabase schemas and TAP assertions. Native concurrency testing requires separate tools. The legacy 0001_initial.sql precedes timestamped migrations. Preserve applied filenames and append new migrations. Keep operational queries in operations and synthetic setup in tests. Never include demo data in production migrations.

Use docs/architecture for designs, docs/decisions for unique numbered ADRs, docs/reports for milestone records, docs/ui for screenshots and docs/research for studies. ADR-010 covers privacy. [ADR-014](../decisions/ADR-014-converter-isolation.md) records converter isolation, previously assigned the same number.
