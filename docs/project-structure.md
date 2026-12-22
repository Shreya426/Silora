# Silora repository map

Start with the [setup guide](development.md) and [organization decisions and command reference](architecture/repository-organization.md).

| Path | Ownership |
| --- | --- |
| `AGENTS.md`, `.gitignore`, `.env.example` | Engineering constraints, local exclusions and configuration template |
| `package.json`, `package-lock.json` | Database tooling and root shortcuts |
| `apps/web/src/app` | Next.js routes, layouts, global styles and server handlers |
| `apps/web/src/components/{layout,ui}` | Shared shell and UI primitives |
| `apps/web/src/features` | Activity, assistant, cases, dashboard, documents, intelligence, investigations, reconciliation, study and workspace |
| `apps/web/src/lib` | API transport and session handling, Supabase clients, formatting and environment validation |
| `apps/web/e2e`, `apps/web/scripts` | Browser scenarios and environment tooling. Hosted journeys require separate authorization. |
| `services/api/pyproject.toml` | API package, runtime pins, worker and dev extras, converter group and check settings |
| `services/api/app` | FastAPI assembly, settings, identity, routes, schemas, services, repositories, integrations and workers |
| `services/api/tests` | Pytest suites, synthetic fixtures, local pipeline, benchmarks and evaluation drivers |
| `scripts` | Repository-level document evaluation and separately authorized hosted verification |
| `supabase` | CLI configuration, ordered migrations, operational SQL and isolated database tests |
| `docs` | Design, decisions, guides, research, UI captures and historical reports |

## Reading paths

- [System design](architecture/system-design.md), [data model](architecture/data-model.md), [security](architecture/security.md) and [technology decisions](decisions/ADR-001-technology-stack.md)
- [Development](development.md), [Supabase](supabase.md), [worker operations](document-worker.md) and [observability](architecture/observability.md)
- [Investigations](investigations.md), [document intelligence](document-intelligence.md) and [research](research/problem-validation.md)
- [Phase 4 readiness](reports/phase-4-readiness.md), [governance](reports/phase-5.md), [closure](reports/phase-5-closure.md), [reconciliation](reports/phase-6.md), [intelligence](reports/phase-7.md), [investigations](reports/phase-8.md) and [operations](reports/phase-9.md)

[Technical report index](reports/README.md) · [Railway deployment](railway.md)

Reports describe their original milestones. Use the current manifests and setup guide for installation.
