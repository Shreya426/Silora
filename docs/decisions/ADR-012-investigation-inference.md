# ADR-012 · Investigation inference and continuity

Accepted for local development. This updates ADR-005 and ADR-006 for Phase 8.

## Decision

Use LangGraph for one bounded turn. Store explicit input, execution and output contracts in PostgreSQL. Replay the existing reconciliation service and load an optional immutable analysis. Do not serialize the entire graph state, source documents or credentials to a checkpoint service. Resume at the last committed turn. An interrupted write is resolved by refreshing history and checking the sequence.

The case workflow has no provider client. The development-only Groq adapter can run before any case is opened. It sends the same five fictional evidence packets regardless of user activity. It returns a typed request for a next check and a source code. Admissible check and source combinations are explicit. Locally associate the suggestion with an applicable verified claim, label it AI-selected and show the original evidence. No generated prose or arithmetic is accepted.

## Consequences

A case cannot change an outbound packet, even through prompt injection, telemetry or a user-provided synthetic flag. Disable LangSmith tracing. Do not install a second orchestrator, retrieval index or provider gateway. The tradeoff is narrower questions and guidance than open-ended inference. The optional catalogue incurs up to ten requests per development process start including timeouts. Live customer inference needs a separate approved purpose, consent, provider, retention and egress design.
