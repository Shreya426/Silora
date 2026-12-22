# Silora API

## Responsibilities
FastAPI owns server-side authorization, request validation, document processing, AI orchestration, deterministic reconciliation, report generation, and persistence. Keep routes thin; put business logic in services. Verify Supabase bearer JWTs and workspace membership on every operation. PostgreSQL RLS remains an independent enforcement layer.

## Investigation boundary

LangGraph coordinates bounded investigation turns over case evidence. The case workflow does not send records to Groq. The optional development adapter accepts fixed fictional inputs. See [ADR-012](../../docs/decisions/ADR-012-investigation-inference.md).

## Local setup

Use the [development guide](../../docs/development.md) for environment configuration and the [Railway guide](../../docs/railway.md) for separate service credentials.

```powershell
cd services/api
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install ".[worker,dev]"
uvicorn app.main:app --reload
```

The API includes health, identity, workspaces, cases, documents, review, reconciliation, intelligence, investigations and assistant routes. See [runtime roles and checks](../../docs/architecture/repository-organization.md). See [security](../../docs/architecture/security.md) and [configuration](../../docs/supabase.md).
