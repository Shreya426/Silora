# Backend foundation

## Responsibilities
FastAPI owns server-side authorization, request validation, document processing, AI orchestration, deterministic reconciliation, report generation, and persistence. Keep routes thin; put business logic in services. Verify Supabase bearer JWTs and workspace membership on every operation. PostgreSQL RLS remains an independent enforcement layer.

## Provider boundary
Define an application-owned extraction interface (for example, `StructuredExtractor`) and inject its implementation. Groq is the initial configurable provider. Keep API keys in backend environment only and model name configurable. Structured output support is model-dependent: check compatibility at startup or handle unsupported schema mode explicitly. Parse and validate all output with Pydantic. Add bounded timeouts/retries and never use an LLM for arithmetic.

## Setup target
Use Python 3.12, a virtual environment, FastAPI, Pydantic v2, an async PostgreSQL/Supabase client, and a Groq SDK behind a provider adapter. See the root README for prerequisites. Commands:

```powershell
cd services/api
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install ".[worker,dev]"
uvicorn app.main:app --reload
```

The API includes health, identity, workspaces, cases, documents, review, reconciliation, intelligence, investigations and assistant routes. See [runtime roles and checks](../../docs/architecture/repository-organization.md). See [security](../../docs/architecture/security.md) and [configuration](../../docs/supabase.md).
