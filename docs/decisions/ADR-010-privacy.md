# ADR-010 — Local privacy inspection before external inference

Accepted design · implementation deferred

## Context

Indian business documents combine tax identifiers, payment details, names and contact information. A model request can disclose unrelated personal data even when the investigation needs only transaction relationships.

## Problem

Minimize disclosure while keeping original evidence and local relationships verifiable.

## Options evaluated

Regex alone is cheap but misses context. General NLP alone has weak coverage of structured identifiers. Provider-side redaction would transmit the original first. Presidio combines recognizers, context and transformation locally.

## Decision

Use Microsoft Presidio as one mandatory inspection and redaction boundary for outbound text. Use spaCy within the analyzer and add tested India-specific recognizers for gaps. Run locally before Groq or any replacement provider. Block unsupported inputs, uncertain results and failed scans. Require authorized review and reinspection before release. See the [privacy architecture](../architecture/privacy-and-pii.md).

## Reasons

One policy covers extraction fragments, prompts and tool outputs. Case-scoped placeholders preserve local associations. Original evidence remains unchanged. Structured values stay local when a deterministic calculation suffices.

## Trade-offs

Local NLP adds memory, model provisioning and language-specific evaluation. False positives reduce context and missed entities can leak data. The model and recognizers cannot guarantee anonymity. Keep the feature dependency separate from API startup.

## When to revisit

Re-evaluate on new scripts, material recall failures, new outbound modalities or provider retention changes. No raw-image or original-document transmission is approved.
