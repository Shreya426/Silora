# Document intelligence · pre-implementation audit

19 December 2026 · Historical baseline before the processing worker and extraction review shipped locally. These observations describe the earlier checkout. For current behavior see [document intelligence](../document-intelligence.md), [worker operations](../document-worker.md) and [the schema foundation](../architecture/document-intelligence-foundation.md).

## Original observations

Paths use A for `services/api/app`, W for `apps/web/src` and T for `services/api/tests`.

| Area | Implementation observed at the time |
| --- | --- |
| Upload | A/api/documents.py and A/services/documents.py use Contributor, an active case, a 25,000,000-byte cap, SHA-256 and duplicate detection. A/services/file_validation.py covers PDF, DOCX, XLSX, CSV, JPEG and PNG. |
| Storage | A/services/storage.py constructs bound keys and checks downloaded bytes. A/repositories/documents.py scopes reads by workspace and nondeleted rows. A/schemas/evidence.py excludes storage paths. |
| Access | A/main.py registers routers under the configured prefix. A/api/workspaces.py supplies Access, Contributor and Admin. A/auth.py verifies identity and membership. A/repositories/postgrest.py uses caller credentials and Decimal. A/services/request_limits.py bounds requests per process. |
| Database | 0001_initial.sql defines document status and field provenance. 20261218000100_tenant_security.sql adds same-case FKs, role checks and review_history. 20261218000200_private_storage.sql and 20261219000100_artifact_scope.sql protect private objects. 20261219000200_investigation_workspace.sql binds uploads, adds activity and content uniqueness. |
| Web | W/features/documents/{upload,library}.tsx serve case and workspace views. W/features/cases/detail.tsx includes the library. W/lib/api/{client,use-resource,contracts}.ts and W/features/workspace/context.tsx handle session transport, cancellation and workspace selection. |
| Runtime | Python 3.12.10 in services/api/.venv. Docling was absent. pytesseract was importable but tesseract was unavailable on PATH. services/api/pyproject.toml already pins several document libraries. No durable worker or broker found. |
| Verification | T/conftest.py disables developer settings. T/test_investigations.py, supabase/tests/database/tenant.test.sql, apps/web/e2e/auth.spec.ts and scripts/verify_hosted.py cover different layers. supabase/tests/replay.mjs currently loads only tenant.test.sql. |

## Local verification at the time

During 4.1 the local regression run passed 33 pytest tests, 33 SQL replay checks and six Vitest tests. Ruff, mypy, TypeScript and ESLint passed. The FastAPI TestClient emitted its existing HTTPX deprecation warning. The replay substitutes Auth and Storage helpers. Browser, hosted, native OCR, concurrency and extraction-quality tests were not run for this audit.
