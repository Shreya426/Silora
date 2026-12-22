# Silora

**Trace an outstanding invoice from the original document to the decision that changed its balance.**

Silora helps Indian MSMEs, suppliers and accounts teams investigate payment discrepancies. A bank transfer may cover several invoices, a reversal can reopen a balance, and a matching amount alone cannot establish which invoice a buyer paid. Silora brings the supporting records, calculations and reviewer decisions together in one workspace.

### A payment that looks like a match

In the fictional Sahya case study, Kaveri Pumps owes **₹4,80,000** on invoice **INV-241**. Two confirmed payments total ₹2,80,000. A ₹20,000 credit note brings the outstanding balance to **₹1,80,000**.

Another transfer matches that amount but lacks the invoice reference. Silora shows it as a candidate and keeps the balance open. A reviewer can inspect the bank entry, request remittance advice and decide whether to allocate the payment. The case study is read-only.

[Local setup](docs/development.md) · [System design](docs/architecture/system-design.md) · [Security](docs/architecture/security.md) · [Railway deployment](docs/railway.md)

## From evidence to a decision

| Task | What Silora does |
| --- | --- |
| Review documents | Validates uploads, queues processing and links extracted fields to source locations. Reviewers can correct or reject values while retaining earlier versions. Upload and conversion support differ by format. |
| Protect sensitive information | Runs local privacy checks and produces restricted and redacted views. Access depends on workspace membership and permissions. |
| Reconcile transactions | Compares invoices, payments, returns, fees and adjustments. Deterministic calculations use confirmed allocations. Suggested or rejected links do not change the balance. |
| Examine financial activity | Shows dated receipts, invoice exposure, counterparty histories and outstanding amounts. Exceptions identify records worth investigating without implying misconduct. |
| Explore relationships | The evidence graph distinguishes confirmed and candidate links. Follow a connection back to the records behind it. |
| Investigate and report | Ask the assistant about a balance or open invoices, inspect citations and review proposed allocations. The notebook records findings, unresolved questions and decisions for export. Financial changes require explicit approval. |

## Architecture

Silora is a modular monolith. The API and processing worker share Python domain code and run as separate processes. The browser never needs privileged Storage or database credentials.

```mermaid
flowchart LR
  Web["Next.js web app"] -->|Sign in| Auth["Supabase Auth"]
  Web -->|Bearer token| API["FastAPI routes and authorization"]
  API -->|Verify signing keys| Auth
  API --> Domain["Case, reconciliation and investigation services"]
  Domain --> Repo["Repositories"]
  Repo --> DB[("PostgreSQL with RLS")]
  API -->|Authorized file operations| Storage["Private Supabase Storage"]
  Worker["Document worker"] -->|Claim jobs and publish results| DB
  Worker -->|Lease and private socket| Broker["Storage broker"]
  Broker -->|Verify lease| DB
  Broker -->|Read original| Storage
  Worker -->|Isolated process| Converter["Document conversion and OCR"]
```

- **Web** uses Next.js, React and TypeScript for sessions, case navigation, evidence review and typed API requests.
- **API** uses FastAPI, Python 3.12 and Pydantic. Routes check identity and access. Domain services own the financial rules. Repositories handle persistence.
- **Processing** uses PostgreSQL-backed jobs, an isolated converter, Docling Parse and Tesseract. Presidio and spaCy support local privacy processing. NetworkX supports evidence analysis.
- **Investigations** use LangGraph to coordinate bounded retrieval, reasoning and validation. The case workflow uses local evidence. The optional development Groq adapter operates on fixed fictional packets. It does not send customer cases for inference or determine financial outcomes. See [the inference decision](docs/decisions/ADR-012-investigation-inference.md).

## Repository map

| Path | Contents |
| --- | --- |
| [apps/web](apps/web/) | Application routes, shared components, feature modules and browser tests |
| [services/api](services/api/) | FastAPI, services, repositories, workers, integrations and Python tests |
| [supabase](supabase/) | Ordered migrations, local configuration, database tests and operational SQL |
| [scripts](scripts/) | Evaluation, explicit hosted verification and processing startup tools |
| [docs](docs/) | Architecture, decisions, setup, research and technical reports |

## Getting started

Use Node.js 22, npm and Python 3.12. Follow the [development guide](docs/development.md) to install the two npm projects and the Python environment, configure Supabase and start the web and API processes.

For local development, copy [.env.example](.env.example) to a new root `.env` only if one does not already exist. These local defaults illustrate the two origins.

```dotenv
NEXT_PUBLIC_API_URL=http://localhost:8000
FRONTEND_ORIGIN=http://localhost:3000
APP_ENV=development
```

Authentication needs a configured [Supabase project](docs/supabase.md). The read-only study also requires sign-in. Document processing needs the [worker and converter](docs/document-worker.md). API health checks can run without hosted credentials.

## Testing

After installation, run each command in the indicated directory. Activate the API environment for Python checks.

| Directory | Commands | Coverage |
| --- | --- | --- |
| `apps/web` | `npm test` · `npm run test:e2e` | Vitest and Playwright with synthetic accounts |
| `apps/web` | `npm run lint` · `npm run typecheck` · `npm run format:check` · `npm run build` | Static checks and optimized Next.js build |
| `services/api` | `python -m pytest -q` · `python -m mypy app` | Domain rules, authentication, processing, assistant permissions and type checks |
| `services/api` | `python -m ruff check app tests` · `python -m ruff format --check app tests` | Python lint and formatting |
| Repository root | `node supabase/tests/replay.mjs` | Local migration replay and SQL assertions using simulated Supabase interfaces |

The [development guide](docs/development.md) covers browser installation and native tests. Local replay cannot establish that hosted grants, policies or migrations are correct.

## Security and deployment

FastAPI verifies bearer tokens and checks workspace membership. PostgreSQL row-level security provides a second boundary. Original documents remain in private Storage. Keep database passwords, provider keys and privileged Supabase keys out of Git and browser bundles. Inject credentials separately for the API, worker and broker.

The [Railway guide](docs/railway.md) covers separate web and API builds, health checks, OAuth redirects and process settings. The worker requires a non-root Linux environment, converter isolation and a private Unix socket shared with the broker. Independent network services alone do not satisfy that requirement.

**Release status** — Railway runtime compatibility, hosted migration history, tenant isolation and recovery must be verified in the target environment. Pending assistant approvals are process-local. Review this constraint before scaling the API.

## Further reading

- [Repository organization](docs/architecture/repository-organization.md) and [complete project map](docs/project-structure.md)
- [Data model](docs/architecture/data-model.md), [privacy controls](docs/architecture/privacy-and-pii.md) and [operational diagnostics](docs/architecture/observability.md)
- [Reconciliation rules](docs/architecture/reconciliation.md) and [evidence graph](docs/architecture/evidence-graph.md)
- [Architecture decisions](docs/decisions/), [technical reports](docs/reports/) and [problem validation](docs/research/problem-validation.md)
