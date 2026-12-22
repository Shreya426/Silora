from uuid import UUID

from app.repositories.postgrest import Postgrest
from app.schemas.document_intelligence.review import (
    FieldReview,
    FieldReviewRecord,
    VersionReview,
    VersionReviewRecord,
)


class DocumentExtractionReviewRepository:
    def __init__(self, db: Postgrest, workspace_id: UUID):
        self.db = db
        self.workspace_id = workspace_id

    def append(self, document_id: UUID, review: FieldReview | VersionReview) -> int:
        values = {
            "p_workspace": str(self.workspace_id),
            "p_document": str(document_id),
            "p_extraction": str(review.extraction_id),
            "p_action": review.action,
            "p_expected": review.expected_revision,
            "p_note": review.note,
            "p_fact": str(review.fact_id) if isinstance(review, FieldReview) else None,
            "p_value": review.new_value if isinstance(review, FieldReview) else None,
        }
        revision, _ = self.db.send("POST", "rpc/review_document_extraction", {}, values)
        return int(revision)

    def decisions(
        self, document_id: UUID, extraction_id: UUID, *, offset: int = 0
    ) -> list[VersionReviewRecord]:
        rows = self.db.rows(
            "document_extraction_reviews",
            {
                "workspace_id": f"eq.{self.workspace_id}",
                "document_id": f"eq.{document_id}",
                "extraction_id": f"eq.{extraction_id}",
                "order": "revision.desc",
                "limit": "100",
                "offset": str(offset),
            },
        )
        return [VersionReviewRecord.model_validate(row) for row in rows]

    def corrections(
        self, document_id: UUID, extraction_id: UUID, *, offset: int = 0
    ) -> list[FieldReviewRecord]:
        rows = self.db.rows(
            "review_history",
            {
                "workspace_id": f"eq.{self.workspace_id}",
                "extraction_id": f"eq.{extraction_id}",
                "document_id": f"eq.{document_id}",
                "order": "revision.desc",
                "limit": "100",
                "offset": str(offset),
            },
        )
        return [FieldReviewRecord.model_validate(row) for row in rows]

    def replacements(self, document_id: UUID, version: UUID, ids: list[UUID]) -> dict[UUID, str]:
        if not ids:
            return {}
        rows = self.db.rows(
            "current_field_reviews",
            {
                "workspace_id": f"eq.{self.workspace_id}",
                "document_id": f"eq.{document_id}",
                "extraction_id": f"eq.{version}",
                "fact_id": "in.(" + ",".join(map(str, ids)) + ")",
            },
        )
        return {UUID(row["fact_id"]): str(row["new_value"]) for row in rows}
