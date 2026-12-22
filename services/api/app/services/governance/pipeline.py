"""Only the worker imports the local privacy runtimes."""

import re
from threading import Lock
from typing import Any

from app.integrations.document_engines.contracts import ParsedDocument
from app.schemas.document_intelligence.processing import Publication

from .detection import Detector
from .entities import observations, repeated_aliases
from .normalization import normalize_fields
from .policy import GovernancePolicy
from .redaction import Redactor


class GovernancePipeline:
    def __init__(self, policy: GovernancePolicy):
        self.policy = policy
        self.lock = Lock()
        self.detector: Detector | None = None

    def derive(self, document: ParsedDocument, output: Publication) -> dict[str, Any]:
        with self.lock:
            if not self.detector:
                self.detector = Detector()
            redactor = Redactor(self.policy)
            pages = []
            size = 0
            explicit = False
            for number, page in enumerate(document.pages, 1):
                text = "\n".join(block.text for block in page.blocks)
                size += len(text)
                if size > 400000:
                    raise ValueError("Governance size limit")
                hits = self.detector.detect(text)
                pages.append(redactor.render(text, hits, number).model_dump(mode="json"))
                for field in output.fields:
                    if (
                        field.fact_type == "invoice.gstin"
                        and field.normalized_value
                        and getattr(field.source_locator, "page", None) == number
                    ):
                        explicit = bool(
                            re.search(
                                r"(?im)^seller gstin\s*(?::|\||-)\s*"
                                + re.escape(field.raw_value)
                                + r"\s*$",
                                text,
                            )
                        )
            conflicts = {
                issue.field_path
                for issue in output.result.validation_errors
                if issue.code == "conflict"
            }
            canonical = normalize_fields(output.fields, conflicts)
            entities = observations(canonical, explicit_seller_gstin=explicit)
            return {
                "status": "ready",
                "mode": self.policy.mode,
                "policy": self.policy.version,
                "pages": pages,
                "canonical": [item.model_dump() for item in canonical],
                "entities": [item.model_dump() for item in entities],
                "duplicates": repeated_aliases(entities),
            }

    def regenerate(self, source: dict[str, Any]) -> dict[str, Any]:
        from .normalization import canonicalize

        with self.lock:
            if not self.detector:
                self.detector = Detector()
            redactor = Redactor(self.policy)
            values = []
            protected = []
            size = 0
            for index, field in enumerate(source["fields"], 1):
                path, raw = field["path"], field["value"]
                label = path.split(".")[-1].replace("_", " ")
                text = f"{label}: {raw}"
                size += len(text)
                if size > 400000:
                    raise ValueError("Projection size limit")
                hits = self.detector.detect(text)
                protected.append(
                    {
                        "fact": field["fact"],
                        "revision": field["revision"],
                        "field": redactor.render(text, hits, index).model_dump(mode="json"),
                    }
                )
                values.append(canonicalize(path, raw, field["row"], conflict=field["conflict"]))
            entities = observations(values, explicit_seller_gstin=False)
            return {
                "status": "ready",
                "version": source["version"],
                "revision": source["revision"],
                "mode": self.policy.mode,
                "policy": self.policy.version,
                "canonical": [v.model_dump() for v in values],
                "protected_fields": protected,
                "entities": [e.model_dump() for e in entities],
                "duplicates": repeated_aliases(entities),
            }
