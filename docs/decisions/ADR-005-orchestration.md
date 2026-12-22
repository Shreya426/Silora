# ADR-005 — LangGraph and Microsoft Agent Framework

Future direction · deployment deferred

## Context

Future investigations mix fixed validation, optional model calls and approval pauses.

## Problem

Resume a reviewed workflow without repeating irreversible effects.

## Options evaluated

Plain Python state machine, LangGraph, Microsoft Agent Framework.

## Decision

Select LangGraph as the only investigation orchestrator. Install it with the first resumable workflow. Plain functions remain sufficient for ordinary synchronous rules. Do not install Microsoft Agent Framework alongside it.

## Reasons

Explicit edges can route deterministic Python steps and bounded model decisions. Checkpoints and interrupts support inspection and human approval. Microsoft Agent Framework also offers graph workflows, checkpoints and approvals, with a useful cross-runtime integration story. Silora has no .NET requirement. LangGraph maps Python validation, branching and interrupts directly to the existing service boundaries. Keep model transport in the Groq adapter and persist minimal state references rather than documents.

## Trade-offs

Persisted state creates privacy and migration obligations. Resume can replay nodes. Scope checkpoint IDs to authorized tenants, version schemas and make effects idempotent.

## When to revisit

Compare execution traces, failure recovery and cost on synthetic cases before adoption. Reconsider Microsoft for .NET integration or plain Python for short linear flows.
