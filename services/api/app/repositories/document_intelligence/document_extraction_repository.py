from uuid import UUID

from app.repositories.postgrest import Postgrest
from app.schemas.document_intelligence.extraction import ExtractedField, ExtractionVersion


class DocumentExtractionRepository:
    def __init__(self, db: Postgrest, workspace_id: UUID):
        self.db = db
        self.workspace_id = workspace_id

    def versions(self, document_id: UUID, *, offset: int = 0) -> list[ExtractionVersion]:
        rows = self.db.rows(
            "document_extractions",
            {
                "workspace_id": f"eq.{self.workspace_id}",
                "document_id": f"eq.{document_id}",
                "order": "version.desc",
                "limit": "50",
                "offset": str(offset),
            },
        )
        return [ExtractionVersion.model_validate(row) for row in rows]

    def fields(
        self, document_id: UUID, extraction_id: UUID, *, offset: int = 0
    ) -> list[ExtractedField]:
        rows = self.db.rows(
            "extracted_facts",
            {
                "workspace_id": f"eq.{self.workspace_id}",
                "document_id": f"eq.{document_id}",
                "extraction_id": f"eq.{extraction_id}",
                "select": ",".join(ExtractedField.model_fields),
                "order": "row_index.asc.nullsfirst,fact_type.asc,id.asc",
                "limit": "100",
                "offset": str(offset),
            },
        )
        return [ExtractedField.model_validate(row) for row in rows]

    def version(self, document_id: UUID, extraction_id: UUID) -> ExtractionVersion:
        return ExtractionVersion.model_validate(
            self.db.one(
                "GET",
                "document_extractions",
                {
                    "workspace_id": f"eq.{self.workspace_id}",
                    "document_id": f"eq.{document_id}",
                    "id": f"eq.{extraction_id}",
                },
            )
        )

    def pages(self, document_id: UUID, extraction_id: UUID) -> list[str]:
        rows = self.db.rows(
            "extraction_processing_metadata",
            {
                "workspace_id": f"eq.{self.workspace_id}",
                "document_id": f"eq.{document_id}",
                "extraction_id": f"eq.{extraction_id}",
                "select": "page_methods",
            },
        )
        return list(rows[0]["page_methods"]) if rows else []

    def field(self, document_id: UUID, extraction_id: UUID, fact_id: UUID) -> ExtractedField:
        return ExtractedField.model_validate(
            self.db.one(
                "GET",
                "extracted_facts",
                {
                    "workspace_id": f"eq.{self.workspace_id}",
                    "document_id": f"eq.{document_id}",
                    "extraction_id": f"eq.{extraction_id}",
                    "id": f"eq.{fact_id}",
                    "select": ",".join(ExtractedField.model_fields),
                },
            )
        )
