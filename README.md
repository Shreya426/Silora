# Silora

### Financial intelligence that goes beyond transaction matching.

Silora helps Indian MSMEs investigate payment discrepancies. It connects invoices, bank transactions and counterparty histories so teams can trace an open balance to its source, use AI to investigate gaps and review proposed allocations.

### When a matching payment isn't proof of settlement

In the fictional, read-only case study, Kaveri Pumps owes **₹1,80,000** on invoice **INV-241**. A transfer matches the balance but lacks the invoice reference, so Silora flags it for review and keeps the balance open.

[Local setup](docs/development.md) · [System design](docs/architecture/system-design.md) · [Security](docs/architecture/security.md) · [Railway deployment](docs/railway.md)

## One connected platform. Multiple layers of financial intelligence.

| Capability | What you can do |
| --- | --- |
| **Document intelligence** | Check extracted fields against their source documents. |
| **Privacy and governance** | Review redactions and trace corrections over time. |
| **Transaction reconciliation** | Recalculate balances after instalments, reversals and credit notes. |
| **Financial intelligence** | Identify outstanding amounts and unusual payment patterns. |
| **Counterparty intelligence** | Review each customer’s or supplier’s invoices, payments and adjustments together. |
| **Evidence graph** | Trace confirmed and suggested relationships back to supporting records. |
| **AI-assisted investigations** | Ask about a discrepancy and inspect the cited evidence. |
| **Investigation reporting** | Export findings, unresolved questions and reviewer decisions. |

### What makes Silora different?

Reviewers can follow an exception from a counterparty’s payment history to the original bank entry, see why the match is uncertain and decide whether to approve it.

## Architecture

Silora is a **modular monolith**. The FastAPI backend and isolated document worker share Python domain logic and run as separate processes.

```mermaid
flowchart TD
    Web["Next.js · React · TypeScript"] -->|Sign in| Auth["Supabase Auth"]
    Web -->|Bearer token| API["FastAPI · Authorization"]
    API -->|Verify signing keys| Auth
    API --> Domain["Domain services"]
    Domain --> Docs["Document intelligence"]
    Domain --> Finance["Reconciliation and counterparty analysis"]
    Domain --> Investigation["LangGraph investigations"]
    Domain --> Repo["Repositories"]
    Repo --> DB[("Supabase PostgreSQL · Row-level security")]
    API --> Storage["Private Supabase Storage"]
    Worker["Document worker"] -->|Claim jobs and save results| DB
    Worker --> Converter["Isolated conversion and OCR"]
    Worker -->|Private socket| Broker["Storage broker"]
    Broker -->|Verify lease| DB
    Broker -->|Read originals| Storage
```

LangGraph coordinates evidence retrieval and investigation steps. Case investigations use local evidence. The optional [Groq development adapter](docs/decisions/ADR-012-investigation-inference.md) uses only fixed synthetic evidence. The backend calculates balances, and only authorized reviewers can approve proposed allocations.

See the [system design](docs/architecture/system-design.md) for implementation details.

## Engineering principles

- **Traceability** — Link extracted fields and findings to their sources.
- **Financial correctness** — Calculate balances from confirmed allocations and adjustments.
- **Explicit uncertainty** — Separate suggested links from verified facts and flag missing evidence.
- **Privacy** — Restrict access to originals and redact sensitive information.
- **Human oversight** — Require authorization and record reviewer decisions.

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
