# Specialist implementation matrix

Historical dependency evaluation. Candidate commands below are for isolated experiments. Use the [project manifest](../../services/api/pyproject.toml) and [setup guide](../development.md) for current installation.

The module column names intended responsibilities inside the existing modular monolith. “Later” means only with the feature that consumes it. Installed status covers the inspected Silora Python environment and declared Node dependencies. External services and native executables are listed separately.

## Core dependencies

| Technology | Module and responsibility | Present / timing | Why this choice over alternatives | Dependencies and license |
| --- | --- | --- | --- | --- |
| Next.js, React, TypeScript | Web presentation and SSR | Yes · retain | Existing server components and typed client preserve the security boundary over a second UI stack | Node 22, MIT / Apache-2.0 |
| Tailwind, shadcn/ui, React Hook Form, Zod | Web styling, components, form state and input schemas respectively | Yes · retain | Native actions suffice for login. Use the installed form library for complex forms instead of a second form toolkit | React 19, MIT |
| Supabase JS and SSR | Web identity and caller-scoped profile | Yes · retain | Cookie refresh and verified user over custom session state | MIT, pin SSR and test upgrades |
| FastAPI, Uvicorn, Pydantic, Pydantic Settings | API routes, ASGI, validation and configuration | Yes · retain | Typed Python services over a second backend runtime | Python 3.12, MIT / BSD |
| Supabase Auth, PyJWT with cryptography | Identity and API verification | Yes · retain | Asymmetric verification with known issuer over homegrown token parsing | Managed Auth terms, MIT and Apache/BSD dependencies |
| Supabase PostgreSQL, RLS, Storage | Authoritative rows, tenant policy and private objects | Hosted · retain | Referential integrity and membership enforcement without extra stores | PostgreSQL License, managed terms and egress |
| PostgREST through HTTPX | API data access | Yes · retain | Caller JWT reaches RLS. Keep one request path instead of adding an ORM | HTTPX BSD, PostgREST MIT. Bounded HTTPS requests |
| Supabase Python SDK | Optional SDK support within existing backend | Installed · freeze existing use | No duplicate repository implementation. Prefer existing HTTPX for current reads | MIT, shares HTTPX dependencies |
| Python Decimal and integer minor units | Reconciliation rules | Standard library · retain | Exact money over binary floats or probabilistic results | PSF, explicit rounding policy |

## Feature-specific dependencies

| Technology | Module and responsibility | Present / timing | Why this choice over alternatives | Dependencies and license |
| --- | --- | --- | --- | --- |
| [Docling](https://docling-project.github.io/docling/usage/supported_formats/) | Documents · structure, layout, tables and source locators | No · first parsing milestone | One document representation across formats over a parser chain | MIT code, separate weights, native wheels and pandas transitively. Separate parser environment |
| [Presidio Analyzer and Anonymizer](https://microsoft.github.io/presidio/) | Privacy · local entity recognition and replacement | No · before external text processing | One recognizer registry and transformation policy over ad hoc regex substitution | MIT, spaCy dependency. Keep content local |
| [spaCy](https://spacy.io/usage/models) | Privacy · Presidio NLP engine | No · with Analyzer | Supports contextual entities within Presidio. No parallel NER pipeline | MIT engine, check each language model license and version |
| Indian recognizers | Privacy · PAN, GSTIN, Aadhaar, IFSC, account, phone, email | No · with privacy | Extend missing coverage after testing supplied recognizers. Reuse existing email and phone detectors where adequate | First-party rules plus Presidio, synthetic fixtures, no lookup service |
| [Polars](https://docs.pola.rs/api/python/stable/reference/api/polars.DataFrame.write_parquet.html) | Transactions · typed normalization, joins, group totals and native Parquet | No · tables milestone | Lazy columnar operations without direct pandas or PyArrow use | MIT, native CPU wheel. Validate Decimal precision and overflow |
| [RapidFuzz](https://github.com/rapidfuzz/RapidFuzz) | Matching · rank blocked textual candidates | No · matching milestone | Efficient string scorers over all-pairs Python loops or embeddings | MIT, native wheels. Pin scorer and normalization |
| [NetworkX](https://networkx.org/documentation/stable/) | Evidence · bounded case traversal | No · graph milestone | Directed multiedges and paths over operating Neo4j | BSD-3-Clause, memory grows with graph. Use SQL first for simple joins |
| [LangGraph](https://docs.langchain.com/oss/python/langgraph/interrupts) | Investigation · state transitions, checkpoints, approval pauses | No · first resumable investigation | Explicit Python steps fit existing services. Avoid a second runtime or orchestration framework | MIT, review checkpoint driver and persistence policy separately |
| Groq SDK | Provider adapter · model transport | Yes, inactive · retain | Existing adapter direction over a gateway | Apache-2.0 SDK, hosted provider terms and model terms are separate |
| [OpenTelemetry](https://opentelemetry.io/docs/languages/python/) | Operations · trace context, spans and OTLP export | API 1.46.2 via FastAPI only · add SDK on first instrumented path | Vendor-neutral instrumentation across HTTP, jobs and graph nodes over multiple tracing clients | Apache-2.0. Match API, SDK and exporter versions. Use an approved private sink |

## Optional dependencies

| Technology | Module and responsibility | Present / timing | Why or when to use it | Dependencies and license |
| --- | --- | --- | --- | --- |
| [Tesseract](https://github.com/tesseract-ocr/tesseract) | Documents · OCR engine for scans via Docling | Binary absent from PATH · only if scan scope requires it | Choose one configured engine. Benchmark Indian scripts against Docling defaults before rollout | Apache-2.0 engine, native install and pinned language packs |
| pytesseract | Legacy OCR wrapper | Yes · remove direct pin after confirming no consumers | Docling can use its Tesseract CLI adapter directly. No second OCR path | Apache-2.0 wrapper, requires executable |
| [openpyxl](https://openpyxl.readthedocs.io/) | Documents · XLSX cell addresses and formulas | Yes · move out of base API | Direct use only if Docling loses exact sheet/cell references. May remain transitive | MIT, no formula evaluation |
| [python-docx](https://python-docx.readthedocs.io/) | Documents · DOCX table and paragraph inspection | Yes · move out of base API | Direct use only for a demonstrated structural gap in Word output | MIT, lxml. Docling may require it |
| [pdfplumber](https://github.com/jsvine/pdfplumber) | Documents · digital PDF coordinates | Yes · remove direct pin unless fixture demands it | Narrow fallback for demonstrated table geometry failures, no OCR | MIT, pdfminer.six and rendering dependencies |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | Documents · native PDF rendering | Yes · recommend removing before distribution | Duplicates PDF parsing. Reconsider only for a measured gap with license clearance | AGPL-3.0 or commercial. Review existing use and redistribution now |
| [OCRmyPDF](https://ocrmypdf.readthedocs.io/) | Documents · searchable derivative PDFs | No · skip | Only if searchable PDF export becomes required. OCR text extraction alone does not justify it | MPL-2.0, review external tools including Ghostscript if used |
| [PyArrow](https://arrow.apache.org/docs/python/) | Tables · third-party Arrow interchange | No · skip | Require a specific Arrow-only consumer or unsupported Parquet feature. Polars already writes Parquet | Apache-2.0, native libraries |
| pandas | Parser internals only | Absent currently · transitive only | Docling Core declares it. Keep Silora table logic in Polars | BSD-3-Clause, NumPy footprint |
| [DeepDiff](https://github.com/seperman/deepdiff) | Review · nested revision display | No · skip | Explicit field comparisons suffice. Consider only for nested version presentation, never evidence validity | MIT, compare normalized typed payloads without sensitive output |
| [SQLAlchemy Core](https://docs.sqlalchemy.org/en/20/core/) | Data access · SQL composition | No · skip | Prefer caller-scoped PostgREST and transactional invoker RPCs. See ADR-002 | MIT, needs driver, pooling and verified RLS context |
| [Microsoft Agent Framework](https://learn.microsoft.com/en-us/agent-framework/overview/) | Alternative investigation orchestration | No · excluded | Python and .NET workflows are useful for cross-runtime teams. Silora already has one Python orchestration choice | MIT core, connector and hosted service terms vary |
| Python csv and email | Documents · delimited records and message envelopes | Standard library · only where needed | Preserve physical source coordinates and MIME structure when a converter cannot | PSF, bound attachment size and nesting |

## Deferred infrastructure

| Technology | Potential owner and responsibility | Timing and alternative | Considerations |
| --- | --- | --- | --- |
| Prometheus | Operations · time-series retention | No project deployment. Add only for alerting or long-term metrics beyond the chosen OTLP sink | Apache-2.0, cardinality and retention cost |
| Grafana | Operations · dashboards | No project deployment. Add only when shared operational dashboards are needed | OSS AGPL-3.0, review hosting terms |
| OPA / OpenFGA | Authorization · contextual policies / delegated relations | Neither deployed. Keep RLS until federation or delegated access demands more | Apache-2.0, additional decision data and synchronization |
| LiteLLM | Providers · multi-model routing | Absent. Keep one Groq adapter until multiple providers require shared budgets | MIT core plus separate enterprise terms |
| Temporal / Celery / Redis | Jobs · durable workflows / workers / broker | None provisioned. Start with bounded database-backed jobs when needed | Temporal MIT, Celery BSD, Redis license varies by release. Operational and replay costs |
| pgvector / external vector store | Retrieval · semantic search | No project index or separate store. Benchmark SQL first | PostgreSQL License for pgvector. Review derivative data retention and vendor terms |
| Neo4j | Evidence · separate graph persistence | Excluded. PostgreSQL and bounded NetworkX views suffice | Community GPLv3, separate enterprise terms and duplicated access rules |

## Dependency review and Windows commands

Current packaging uses a single HTTPX runtime pin. PyMuPDF supports development fixtures. The converter group installs Docling parsing, PDF rasterization and image decoding separately. The remaining specialist candidates below require evaluation before adoption.

Python 3.12.10 meets the published Python ranges of the selected top-level packages. Presidio Analyzer 2.2.366 accepts Pydantic 2.14.4 and requires NumPy below 2.5. Docling Core 2.110.0 declares pandas and Pydantic Settings at least 2.14.0, compatible at the metadata level with 2.16.4. These are metadata checks, not a resolved or tested future lockfile. Check [Docling Slim extras](https://pypi.org/project/docling-slim/2.159.1/), [Docling Core](https://pypi.org/project/docling-core/2.110.0/), [Presidio](https://pypi.org/project/presidio-analyzer/2.2.366/) and [OpenTelemetry SDK](https://pypi.org/project/opentelemetry-sdk/1.46.2/) before locking.

From the repository root, use the existing API checks for the current scope.

```powershell
Set-Location services\api
.\.venv\Scripts\python.exe -m pip check
```

For a future approved feature, choose **one** entry below. Each creates a disposable evaluation environment, keeping heavy packages out of the API. These are review candidates, not production locks. The documents entry targets local PDF, DOCX and XLSX conversion. It omits additional OCR engines. Check model availability, memory, wheel support and licenses on the target host before enabling it.

```powershell
# Run from services\api
$packages = @{
  documents = @('docling-slim[convert-core,format-pdf,format-docx,format-xlsx,models-local]==2.159.1')
  privacy = @('presidio-analyzer==2.2.366','presidio-anonymizer==2.2.366')
  tables = @('polars==2.2.0')
  matching = @('rapidfuzz==4.0.1')
  evidence = @('networkx==3.7')
  investigation = @('langgraph==1.3.5')
  tracing = @('opentelemetry-sdk==1.46.2')
}
$feature = 'documents'
$environment = Join-Path '.venv' "evaluation-$feature"
.\.venv\Scripts\python.exe -m venv $environment
$python = Join-Path $environment 'Scripts\python.exe'
$selected = $packages[$feature]
& $python -m pip install --dry-run --only-binary=:all: @selected
if ($LASTEXITCODE -ne 0) { throw 'Resolve dependency or wheel conflicts before installation' }
& $python -m pip install --only-binary=:all: @selected
if ($LASTEXITCODE -ne 0) { throw 'Installation failed' }
& $python -m pip check
```

For a feature shipped inside the API, test the combined constraints in a clean disposable environment with `& $python -m pip install --dry-run ".[worker,dev]" @selected`. Resolve issues before changing manifests. Pin transitive dependencies and model artifacts after synthetic acceptance tests. Keep worker-only groups independently locked. Do not add a package just because its evaluation command exists.
