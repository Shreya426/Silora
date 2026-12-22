# Synthetic conversion corpus

All names, identifiers and transactions are invented. Never add customer evidence here. source.json contains authored pages in reading order. generate.py renders them using PyMuPDF and Pillow, without invoking the converter. The low-resolution JPEG is blurred and compressed. The rotated PNG is turned 90 degrees. scan.pdf has an image-only page. mixed.pdf has one native and one image page. The generator also produces a two-page invoice and examples with missing fields, ambiguous headings, unrelated content, conflicting labels, an invalid date and malformed grouping.

ground_truth.json contains separately hand-authored, source-checked category decisions, page counts, page-specific anchors, expected data rows, designated OCR pages and selected normalized scalar fields. Values are compared with the original authored content, including when degradation makes the document hard to read. These fixtures have no independent human sign-off or held-out test split. Use the full source to review annotations when changing the dataset. Do not regenerate labels from engine output.

Run `services/api/.venv/Scripts/python.exe scripts/evaluate_documents.py` from the repository root with the isolated converter installed. evaluation.json contains per-input results. Raw inputs are generated in temporary storage and removed after each run. To inspect a sample, generate a fresh local copy with `services/api/.venv/Scripts/python.exe services/api/tests/fixtures/document_intelligence/generate.py services/api/.venv/fixtures`.

## Metrics

- Character recall sums matched character blocks divided by reference length after case and whitespace folding. SequenceMatcher uses autojunk=False. This measure does not penalize insertions directly.
- OCR similarity averages the SequenceMatcher ratio for the four designated scan pages. This is a string similarity score, not calibrated confidence or word accuracy.
- Page preservation requires the correct count. An anchor succeeds only when its text occurs on the expected page with a nonempty bounding box. Geometry precision is unmeasured.
- Table rows require an exact ordered cell list. The six annotated rows have explicit separators. A separate native regression test uses independently positioned columns. Merged and complex scanned tables are unverified.
- Category decisions include correct abstentions. The 62 scalar checks exclude repeated rows and measure exact normalized value matches on selected fields. They do not measure false positives across all possible fields.
- Latency includes subprocess startup and conversion, excluding downstream classification, database, network and queue wait. The 95th nearest rank is the slowest observation for this small sample. Host load affects timings.

The degraded JPEG accounts for both missing anchors, both missing normalized values and the single category mismatch. The system abstained. These results are a development baseline only. Before setting release thresholds, add independent template families, scripts, fonts, handwriting and noisy scans and obtain human review.

## Final batch timing

Run `services/api/.venv/Scripts/python.exe services/api/tests/benchmark_pipeline.py` from the root for the sequential 17-file corpus and a concurrent invoice/scan pair. It reports converter wall time, recognition time and downstream extraction time separately without rewriting the quality baseline. See the [final batch report](../../../../../docs/document-intelligence.md).
