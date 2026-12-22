# ADR-006 — Groq and provider abstraction

Future direction · deployment deferred

## Context

The Groq SDK is already installed. No model is called.

## Problem

Avoid coupling evidence validity to provider output or pricing.

## Options evaluated

Direct SDK throughout services, typed adapter, LiteLLM gateway.

## Decision

Plan one backend adapter with Groq first. Accept only locally minimized, Presidio-inspected and redacted payloads under [ADR-010](ADR-010-privacy.md). Fail closed when inspection is unavailable. Defer LiteLLM.

## Reasons

A small interface accepts minimized input and returns locally validated Pydantic output with model and schema versions. Enforce timeout, token, concurrency and retry limits. Python owns arithmetic.

## Trade-offs

Gateway routing and budget reporting are absent. Model capabilities and retention terms vary. SDK licensing does not cover hosted inference.

## When to revisit

Evaluate LiteLLM when multiple providers require central budgets, routing or failover. Check enterprise-only features and data terms.
