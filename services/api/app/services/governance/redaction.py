"""Conservative preview. Preserve whitespace and fixed headings, never residual prose."""

import re

from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig, RecognizerResult

from app.schemas.governance import OffsetMap as Mapping
from app.schemas.governance import PagePreview as ProtectedPage
from app.schemas.governance import Span as Detection

from .policy import GovernancePolicy

HEADINGS = {
    "invoice",
    "invoice number",
    "invoice date",
    "seller",
    "buyer",
    "account",
    "name",
    "email",
    "phone",
    "address",
    "total",
    "bank",
    "gstin",
    "pan",
    "aadhaar",
    "tax invoice",
    "payment receipt",
    "bank statement",
    "amount",
    "reference",
}


def protect_gap(text: str) -> str:
    def protect(match: re.Match[str]) -> str:
        if not match.group().strip():
            return " "
        label = match.group().strip().casefold()
        return label.upper() if label in HEADINGS else "[HIDDEN]"

    return re.sub(r"[^:\n|]+", protect, text)


class Redactor:
    def __init__(self, policy: GovernancePolicy):
        self.policy = policy
        self.engine = AnonymizerEngine()  # type: ignore[no-untyped-call]

    def render(self, text: str, hits: list[Detection], page: int) -> ProtectedPage:
        ranges: list[tuple[int, int, str]] = []
        for hit in sorted(hits, key=lambda h: (h.start, -h.end)):
            if not 0 <= hit.start < hit.end <= len(text):
                raise ValueError("Invalid sensitive span")
            if ranges and hit.start < ranges[-1][1]:
                start, end, kind = ranges[-1]
                ranges[-1] = (start, max(hit.end, end), kind if end >= hit.end else "SENSITIVE")
            else:
                ranges.append((hit.start, hit.end, hit.entity))
        pieces = []
        mapping = []
        cursor = offset = 0
        for start, end, kind in ranges:
            gap = protect_gap(text[cursor:start])
            offset += len(gap)
            config = (
                OperatorConfig(
                    "mask", {"masking_char": "*", "chars_to_mask": end - start, "from_end": False}
                )
                if self.policy.mode == "mask"
                else OperatorConfig("replace", {"new_value": f"[{kind}]"})
            )
            replacement = self.engine.anonymize(
                text[start:end],
                [RecognizerResult(kind, 0, end - start, 0.0)],
                operators={kind: config},
            ).text
            if replacement != ("*" * (end - start) if self.policy.mode == "mask" else f"[{kind}]"):
                raise ValueError("Unsafe redaction output")
            pieces.extend([gap, replacement])
            mapping.append(
                Mapping(
                    source_start=start,
                    source_end=end,
                    output_start=offset,
                    output_end=offset + len(replacement),
                )
            )
            offset += len(replacement)
            cursor = end
        pieces.append(protect_gap(text[cursor:]))
        return ProtectedPage(page=page, preview="".join(pieces), detections=hits, mapping=mapping)
