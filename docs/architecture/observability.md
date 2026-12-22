# Observability

Use OpenTelemetry as the sole instrumentation API for backend operations. FastAPI already depends on the API package. No SDK pipeline or collector is configured. Start with manual spans and a test exporter in isolation. Add one OTLP exporter only after selecting an approved destination.

## Trace design

| Boundary | Record | Watch |
| --- | --- | --- |
| Request and worker handoff | Random trace ID, operation, enqueue and start times | Failures, queue age and retries |
| Document conversion | Format, parser version, bounded page-count band, OCR used | Duration, timeout rate, validation failures |
| Privacy | Policy version, passed, blocked or review result | Inspection failures and blocked exports |
| Matching and evidence | Rule version, result category, truncated flag | Ambiguity, reconciliation errors and traversal limits |
| LangGraph | Allowlisted node name, checkpoint operation, pause or resume, retry count | Replay failures and approval wait time |
| Provider | Model alias, duration, aggregate token counts and schema result | Latency, cost and invalid responses |

Propagate sanitized trace context across trusted calls and link asynchronous retries to the original operation. Use a fresh span for a resume and link it to the suspended operation. Recheck authorization independently. Never forward arbitrary baggage to a model provider.

Keep raw documents, identifiers, prompts, model outputs, signed URLs, SQL, headers, payloads and exception bodies out of telemetry. Use low-cardinality labels, scrub before export, sample successful traces and restrict retention and reader access. Trace IDs are diagnostic only. Review history stays in PostgreSQL. Telemetry outages must not change financial results or release blocked data.

Test with synthetic sentinel values and reject any export containing them. Introduce Prometheus only for proven metrics retention or alerts and Grafana only for shared dashboards. Avoid a second instrumentation SDK.

[OpenTelemetry Python instrumentation](https://opentelemetry.io/docs/languages/python/instrumentation/) · [Sensitive data guidance](https://opentelemetry.io/docs/security/handling-sensitive-data/)
