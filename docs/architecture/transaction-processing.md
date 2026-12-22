# Transaction processing and matching

This design covers candidate techniques and implementation constraints. For current posting rules see [reviewed reconciliation](reconciliation.md).

Use Polars as the single application table engine. Keep document conversion objects behind the parser boundary. Pass typed records and source references, never parser-specific DataFrames, to transaction processing.

1. Validate schema and preserve raw strings, including leading zeros. Normalize whitespace, currency, Indian grouping, dates and debit/credit direction using versioned rules. Reject ambiguous dates and contradictory signs for review. Distinguish zero, missing and invalid values.
2. Use integer minor units for exact joins and sums, or fixed-precision Decimal with an explicit rounding rule. Check bounds and aggregate overflow. Never convert through binary floats. Partition by authorized workspace, case and currency before comparing.
3. Prefer exact reference joins. Verify cardinality and flag duplicate keys before joining. Bound remaining candidates by counterparty, currency, time and amount rules. Use RapidFuzz only on normalized names or references in these blocks. Store the scorer, normalization version, score and alternatives. Do not fuzzy-match monetary values.
4. A deterministic Python service checks dates, balances, tolerances and allocations. Equal scores, missing evidence, duplicates, split payments and ambiguous credits require explicit rule support or review. A high text score cannot settle an invoice. For example, two invoices with the same amount and similar names remain unresolved without disambiguating evidence.
5. Record the rule version, reasons and source fact IDs. Preserve predecessor transactions and review decisions. Use named field comparisons for revisions. Consider DeepDiff only for displaying complex nested changes, with sensitive values excluded.

Use native Polars Parquet output if an authorized derivative is needed. Require a concrete Arrow-only interface before introducing PyArrow. Test exact minor-unit totals, duplicate joins, reversals, currency separation, deterministic tie ordering and repeatability.
