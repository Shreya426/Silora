import re
from typing import Any

from app.integrations.document_engines.contracts import Block, ParsedDocument
from app.schemas.document_intelligence.extraction import ExtractionResult, ValidationIssue
from app.schemas.document_intelligence.processing import MachineField, Publication

from .classification import METHOD, classify_document
from .integrity import check_relationships
from .strategies import STRATEGIES, Strategy
from .validation import validate_value


def label(value: str) -> str:
    return " ".join(value.lower().strip(" .:").split())


class ExtractionBuilder:
    def __init__(self, category: str, strategy: Strategy):
        self.strategy = strategy
        self.category = category
        self.payload: dict[str, Any] = {"category": category}
        self.fields: list[MachineField] = []
        self.issues: list[ValidationIssue] = []
        self.engine_version: str | None = None
        self.table_number = 0
        self.header: list[str | None] = []

    def issue(self, path: str, code: str) -> None:
        reasons = {
            "empty": "The source label has no value.",
            "duplicate": "The same source label and value occur more than once.",
            "conflict": "The label has competing values. Compare all candidates.",
            "duplicate_column": "More than one column maps to the same field.",
            "row_width": "The number of cells differs from the table header.",
            "incomplete_transaction": "Date or debit and credit information is missing.",
            "incomplete_item": "Product or quantity and amount information is missing.",
        }
        self.issues.append(
            ValidationIssue(field_path=path, code=code, explanation=reasons.get(code))
        )

    def add(
        self,
        key: str,
        raw: str,
        locator: dict[str, Any],
        method: str,
        row: dict[str, Any] | None = None,
        index: int | None = None,
    ) -> None:
        if not raw.strip():
            self.issue(key, "empty")
            return
        locator.update(engine_version=self.engine_version, normalization="local-v1." + key)
        target = self.payload if row is None else row
        repeated = key in ("parties", "terms")
        if repeated:
            index = len(target.setdefault(key, []))
        path = (
            f"{self.category}."
            + ((self.strategy.table or "") + "." if row is not None else "")
            + key
        )
        if not repeated and key in target:
            conflict = target[key]["raw_value"] != raw
            self.issue(path, "conflict" if conflict else "duplicate")
            # Keep every source occurrence. Never choose between competing values.
            if conflict:
                target[key]["normalized_value"] = None
                for prior in self.fields:
                    if prior.fact_type == path and prior.row_index == index:
                        prior.normalized_value = None
            self.fields.append(
                MachineField.model_validate(
                    {
                        "fact_type": path + ".candidate",
                        "row_index": len(self.fields),
                        "raw_value": raw,
                        "normalized_value": None,
                        "source_locator": locator,
                        "extraction_method": method,
                        "confidence_reason": "Duplicate or conflicting label",
                    }
                )
            )
            return
        data, valid = validate_value(
            key,
            {
                "raw_value": raw,
                "source_locator": locator,
                "extraction_method": method,
                "confidence_reason": "Uncalibrated label or column match",
            },
        )
        if not valid:
            self.issues.append(
                ValidationIssue(
                    field_path=path,
                    code="invalid_value",
                    row_index=index,
                    explanation=f"Invalid {key} format or precision. Check the original.",
                )
            )
        if repeated:
            target[key].append(data)
        else:
            target[key] = data
        self.fields.append(
            MachineField.model_validate({"fact_type": path, "row_index": index, **data})
        )

    def read_row(self, block: Block, method: str, page: int, position: int) -> bool:
        cells = block.cells
        if len(cells) < 2:
            return False
        names = [self.strategy.columns.get(label(c)) for c in cells]
        table = self.strategy.table
        if table and sum(bool(k) for k in names) >= 2:
            self.table_number += 1
            self.header = names
            if len({k for k in names if k}) != sum(bool(k) for k in names):
                self.issue(table, "duplicate_column")
                self.header = []
            return True
        key = self.strategy.labels.get(label(cells[0]))

        def location(column: int) -> dict[str, Any]:
            return {
                "kind": "cell",
                "row": block.source_row or position,
                "column": column,
                "table": self.table_number if self.header and not key else None,
                "page": page if method != "csv" else None,
            }

        if (
            key
            and len(cells) == 2
            and (not self.header or key in ("total", "subtotal", "tax", "cgst", "sgst", "igst"))
        ):
            self.add(key, cells[1], location(2), method)
            self.header = []
            return True
        if not table or not self.header:
            return False
        if len(cells) != len(self.header):
            self.issue(table, "row_width")
            return True
        items = self.payload.setdefault(table, [])
        row: dict[str, Any] = {}
        for column, (name, text) in enumerate(zip(self.header, cells, strict=True), 1):
            if name and text:
                self.add(name, text, location(column), method, row, len(items))
        if table == "items" and ("product" not in row or not {"quantity", "amount"} & row.keys()):
            self.issue(table, "incomplete_item")
        if table == "transactions" and (
            "transaction_date" not in row or not {"debit", "credit"} & row.keys()
        ):
            self.issue(table, "incomplete_transaction")
        if row:
            items.append(row)
        return True

    def read(self, document: ParsedDocument) -> None:
        for page_number, page in enumerate(document.pages, 1):
            self.engine_version = page.engine_version
            self.header = []
            for position, block in enumerate(page.blocks, 1):
                if self.read_row(block, page.method, page_number, position):
                    continue
                pair = re.fullmatch(r"([^:]{1,60}?)\s*(?::|\s+-\s+)\s*(.*)", block.text)
                if not pair:
                    continue
                key = self.strategy.labels.get(label(pair[1]))
                if not key:
                    continue
                self.header = []
                locator = (
                    {"kind": "page", "page": page_number, "box": block.box}
                    if page.method != "csv"
                    else {"kind": "cell", "row": block.source_row or position, "column": 1}
                )
                self.add(key, pair[2], locator, page.method)


def extract_document(document: ParsedDocument) -> Publication:
    classification = classify_document(document)
    category = classification.category
    builder = ExtractionBuilder(category, STRATEGIES[category]) if category else None
    if builder:
        builder.read(document)
        builder.issues.extend(check_relationships(builder.payload))
    missing = (
        [key for key in builder.strategy.required if not builder.payload.get(key)]
        if builder
        else []
    )
    issues = (
        builder.issues
        if builder
        else [ValidationIssue(field_path="category", code=classification.decision)]
    )
    result = ExtractionResult.model_validate(
        {
            "classification": classification,
            "schema_version": 1,
            "payload": builder.payload if builder else None,
            "validation_errors": issues,
            "missing_fields": missing,
        }
    )
    fields = builder.fields if builder else []
    return Publication(
        status="partially_completed" if missing or issues or not fields else "completed",
        fields=fields,
        result=result,
        page_methods=[p.method for p in document.pages],
        classification_method=METHOD,
    )
