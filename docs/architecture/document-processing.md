# Document processing

The [implementation guide](../document-worker.md) records the current local subset. The following design includes later goals such as Word and spreadsheet extraction, full containment, review and downstream analysis. See [ADR-007](../decisions/ADR-007-documents.md) and the [dependency matrix](specialist-matrix.md).

## From original to evidence

1. FastAPI authenticates the caller, verifies active membership and authorizes the case under RLS. Recheck before a delayed job reads or writes. Future ingestion validates file signature, extension, size, archive expansion and page count. Generate an opaque key, preserve a content hash and retain the original in private Storage. Never trust embedded instructions, links or macros.
2. An isolated, resource-limited backend worker reads exactly that object. Use Docling locally with approved, versioned models and remote services disabled. Bound CPU, memory, elapsed time and temporary storage. Disable network fetches from document contents. Do not pass database secrets to the converter.
3. Retain ordered text and tables alongside a source map. For PDF/image capture page and bounding box or span. For Word use paragraph/table/cell indices. For spreadsheets preserve workbook sheet, row and cell. Record hash, document, method, version, confidence and review state. Mark missing confidence explicitly for review. Never invent a locator or score to satisfy a constraint.
4. Validate typed output with Pydantic and reject broken source references. Normalize transaction candidates locally through [transaction processing](transaction-processing.md). [Privacy inspection](privacy-and-pii.md) must precede any optional external model request. Validate returned types and cited source IDs against the authorized input set.
5. Require review for ambiguous values and missing or conflicting evidence. Retain original values and append corrections. Persist approved results and [evidence relationships](evidence-graph.md) in PostgreSQL through a future authorized write path. Current read-only evidence grants remain in force.

## Routing and acceptance

Use one parser per input. A fallback needs a reproducible accuracy or provenance failure, a scoped routing rule and a regression fixture. Do not run parsers in parallel and vote. If no approved route preserves the source, stop for review.

| Input | Primary route | Only when needed |
| --- | --- | --- |
| Digital PDF | Docling layout and tables | pdfplumber for a documented coordinate failure. Exclude PyMuPDF pending licensing review |
| Scan or image | Docling with one local OCR backend | Prefer Tesseract CLI with tested language packs for required scripts. Skip OCR on usable text. No OCRmyPDF unless searchable derivatives are requested |
| XLSX | Docling | openpyxl for exact cell/formula provenance. Record cached values separately, never execute formulas |
| DOCX | Docling | python-docx for missing paragraph or merged-cell structure |
| CSV | Python csv for faithful row and field locators, then Polars | Explicit encoding and delimiter. Preserve identifiers and leading zeros |
| Email | Defer until approved. Parse MIME envelope locally and route attachments through normal validation | Qualify MSG separately. Bound recursion and never follow external resources |

Test synthetic Indian invoices and ledgers with mixed scripts, skew, merged cells, repeated headers, multi-page totals, leading zeros and malformed archives. Compare exact money and identifier recovery, row alignment, locator correctness, OCR error rate, wall time and peak memory. Require every accepted fact to resolve to its source. Record failures per format and route uncertain outputs to review before enabling a new format.

## Inspecting a published result

Open Review from a document row to compare raw values, typed normalization, human corrections and source references. Reprocessing preserves versions and never inherits approval. See the [workflow, API and verification report](../document-intelligence.md).
