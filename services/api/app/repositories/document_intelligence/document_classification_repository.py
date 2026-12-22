from uuid import UUID

from app.repositories.postgrest import Postgrest
from app.schemas.document_intelligence.classification import StoredClassification


class DocumentClassificationRepository:
    def __init__(self, db: Postgrest, workspace_id: UUID):
        self.db = db
        self.workspace_id = workspace_id

    def get(self, document_id: UUID, extraction_id: UUID) -> StoredClassification:
        row = self.db.one(
            "GET",
            "document_classifications",
            {
                "workspace_id": f"eq.{self.workspace_id}",
                "document_id": f"eq.{document_id}",
                "extraction_id": f"eq.{extraction_id}",
            },
        )
        return StoredClassification.model_validate(row)
