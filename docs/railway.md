# Silora on Railway

This repository contains multiple processes. Connecting the root as a single service does not start the whole application. Nothing in these instructions runs a database migration on boot.

## Public services

Create two services from the same main branch. Use the isolated service roots below. Select the config file explicitly using its repository-absolute path. Keep the Dockerfile path relative to the service root. Leave start overrides blank so Docker CMD expands the injected PORT. If Railway detects a different root, fix it before building.

| Service | Root directory | Config file | Health |
| --- | --- | --- | --- |
| Web | /apps/web | /apps/web/railway.toml | /login |
| API | /services/api | /services/api/railway.toml | /health |

The web image uses Node 22 and its own npm lockfile. It runs npm ci and npm run build, then the Next.js production server on 0.0.0.0. The root npm package is separate local database tooling. The API image installs the Python 3.12 project and runs Uvicorn on 0.0.0.0. Check /ready separately after configuring Supabase. Keep one API instance and one Uvicorn process while pending approvals are held in memory. Restarting invalidates pending proposals.

## Configuration boundaries

Use the root .env.example as a variable inventory. Never upload a local environment file. Inject each process separately. Use a staging project first.

- Web build and runtime require NEXT_PUBLIC_API_URL (public HTTPS API origin without /api/v1), NEXT_PUBLIC_SUPABASE_URL, NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY and FRONTEND_ORIGIN (canonical HTTPS browser origin, no path). Redeploy after public settings change. No service keys, database passwords or provider secrets belong here.
- API requires APP_ENV=production, API_V1_PREFIX=/api/v1, FRONTEND_ORIGIN for CORS, SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY and SUPABASE_SECRET_KEY for privileged server operations. SUPABASE_JWKS_URL is optional and must match the project. Verify ES256 or RS256 signing. Keep synthetic review guidance off. Configure Groq only for approved features and privacy controls.
- Localhost defaults in the environment example, web API and OAuth helpers, API settings and Supabase CLI config support development. Override them in hosted environments. Never give a browser a private Railway hostname. Keep local test endpoints local.
- Configure the production Site URL in Supabase and allow the exact web origin plus /auth/callback. Configure the Google web client with the web origin and the provider callback copied from Supabase. Configure production SMTP and test verification and recovery.
- Review all SQL migrations in order, including the legacy 0001 prefix. Rehearse on disposable staging before any approved rollout. Verify RLS, grants, private silora-documents storage, backups, upload limits, cross-tenant denial and document restoration. Never run hosted verification scripts as build steps.

## Document processing is a separate deployment prerequisite

The web and API images do not include the worker. Two isolated Railway services cannot communicate using the required local Unix socket over private TCP networking. Do not expose the storage broker publicly. Until Linux namespace isolation and a secure shared socket are proven on the target infrastructure, run processing on a compatible separate Linux host with separate OS identities. Do not bypass this by using development mode or injecting the storage secret into the worker.

1. From services/api install Python 3.12 environments for the broker and worker using python -m pip install ".[worker]" in each. The pinned English model requires GitHub download access. Install Tesseract, English trained data, bubblewrap and util-linux including /usr/bin/prlimit. Use a non-root worker. Verify bubblewrap can create the required namespaces on this host.
2. Create a separate virtual environment at /opt/silora-converter using Python 3.12. From services/api upgrade that interpreter to pip 25.1 or later and run /opt/silora-converter/bin/python -m pip install --group converter. Check native imports, OCR and temporary storage quotas. Never pass credentials into the converter.
3. Both processes need APP_ENV=production, SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY, FRONTEND_ORIGIN and the same absolute WORKER_STORAGE_SOCKET in a private directory accessible only to the two identities. Give each its own encrypted WORKER_DATABASE_URL with a separate restricted login. Broker login must be able to SET ROLE silora_storage_broker. Worker login must be able to SET ROLE silora_document_worker.
4. Broker only receives SUPABASE_SECRET_KEY. From the repository root with the broker environment activated run sh scripts/start-processing.sh broker. Enforce socket permissions with the process supervisor and OS group.
5. Worker requires CONVERTER_PYTHON=/opt/silora-converter/bin/python, TESSERACT_EXECUTABLE pointing to the actual executable, OCR_LANGUAGES=eng and a private writable PROCESSING_TEMP_DIR. Leave SUPABASE_SECRET_KEY and GROQ_API_KEY unset. With the worker environment activated run sh scripts/start-processing.sh worker. Supervise both long-running commands and monitor queue age and failures.
6. Validate upload, processing, redaction, review, reconciliation, assistant streaming, confirmation and cancellation with synthetic data. Test restarts, TLS, timeouts, recovery, alerting and rollback before accepting customers.

Windows .venv paths in local development shortcuts and the optional embedded Windows database concurrency harness are not production commands. The optional harness expects external pg and @embedded-postgres/windows-x64 test tooling. See [repository organization](architecture/repository-organization.md) for local checks and [worker operations](document-worker.md) for processing limits.

See [Railway monorepos](https://docs.railway.com/deployments/monorepo) and [configuration as code](https://docs.railway.com/config-as-code/reference).
