# ADR-007 — Docling and specialist parsers

Future direction · deployment deferred

## Context

Evidence includes digital documents, scans and tables.

## Problem

Preserve page, bounding box, sheet, cell and span provenance.

## Options evaluated

Docling, specialist parsers, OCR-only pipelines.

## Decision

Select Docling as the sole primary document converter in an isolated backend environment. Choose only the format and OCR dependencies needed for approved inputs. Require regression evidence for a format-specific fallback. See [routing criteria](../architecture/document-processing.md).

## Reasons

A shared representation reduces mapping drift. Benchmark source fidelity against labelled fixtures, especially cell positions, merged tables and OCR accuracy. Keep pandas inside the converter when required transitively. Polars owns Silora tables. Do not import several parsers to process the same document.

## Trade-offs

Layout models add downloads and memory. Review model licenses separately and resolve PyMuPDF AGPL or commercial terms before use. Reject oversized archives and active content.

## When to revisit

Measure locator accuracy, table structure, OCR quality on Indian scripts, CPU latency and memory before choosing by format.
