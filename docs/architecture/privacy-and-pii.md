# Privacy before external processing

Presidio is the single detection and redaction layer. Use Analyzer with a local spaCy model for contextual entities and Anonymizer for transformations. Test existing recognizers against Indian formats first. Add narrowly scoped recognizers only for gaps. Do not assume any model covers all scripts.

| Entity | Local recognition checks |
| --- | --- |
| PAN | Ten-character structure, tax labels and boundaries. Detect embedded PAN inside GSTIN |
| GSTIN | Fifteen-character structure, state prefix, embedded PAN and checksum. Mask the entire identifier |
| Aadhaar | Normalize spaces and hyphens, check plausible 12-digit structure and Verhoeff where readable. Treat partial and OCR-damaged values as sensitive |
| IFSC | Four bank letters, zero and six alphanumeric branch characters with bank context |
| Account numbers | Bank labels, nearby IFSC and bank-specific lengths. Avoid universal digit-only rules |
| Phone | Country code, national formatting, separators and contact context |
| Email | Address recognizer plus broken lines and OCR spacing. Include aliases and domains |

Business identifiers can identify proprietors. Handle them as sensitive even where public. A failed checksum does not prove a value is safe.

## Outbound policy

1. Authorize the case, confirm allowed purpose and provider terms, and select the smallest necessary fields. Prefer local rules. Never send original files, page images, metadata, hidden sheets, comments or attachments by default.
2. Inspect normalized text and table cells locally, retaining offsets to the original. Resolve overlapping matches by covering the full sensitive span. Replace with opaque case-scoped placeholders or remove entirely. Keep any necessary mapping local, access controlled and short-lived. Do not alter originals.
3. Scan the serialized outbound payload again, including prompts and tool results. Block on inspection errors, unsupported language, low OCR quality, suspected residual PII or unresolved sensitivity. Route to an authorized reviewer for correction and reinspection. A reviewer cannot bypass a failed inspection.
4. Only the provider adapter may transmit an approved redacted payload. Validate the response locally, reject unknown placeholders and ungrounded citations, and inspect before display or persistence. Keep raw data, mappings and prompts out of logs, traces, checkpoints and exception messages.

Detection has false positives and false negatives, especially with handwriting, names, mixed scripts, uncommon account formats and unlabelled digits. Test each entity and language on synthetic positive, negative and adversarial examples. Measure recall, precision and residual leakage after serialization. A known leak blocks release for that route. Human approval is required for uncertain classifications. No external inference is currently enabled.

[Presidio recognizer development](https://microsoft.github.io/presidio/analyzer/adding_recognizers/) · [Provider decision](../decisions/ADR-006-providers.md)


## Phase 5 implementation

See [the implemented controls](../reports/phase-5.md). Current execution is local only. The earlier outbound steps are future design considerations. No external inference path is enabled. Format detection is deliberately conservative and checksum verification is still open.
