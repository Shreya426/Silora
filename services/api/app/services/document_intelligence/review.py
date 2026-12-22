from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel

from app.repositories.document_intelligence.document_classification_repository import (
    DocumentClassificationRepository,
)
from app.repositories.document_intelligence.document_extraction_repository import (
    DocumentExtractionRepository,
)
from app.repositories.document_intelligence.document_extraction_review_repository import (
    DocumentExtractionReviewRepository,
)
from app.repositories.governance import GovernanceRepository
from app.repositories.postgrest import Postgrest
from app.schemas.document_intelligence.classification import StoredClassification
from app.schemas.document_intelligence.extraction import ExtractedField, ExtractionVersion
from app.schemas.document_intelligence.review import (
    FieldReview,
    FieldReviewRecord,
    VersionReview,
    VersionReviewRecord,
)

from .validation import validate_value


class ReviewPage(BaseModel):
    extraction: ExtractionVersion
    classification: StoredClassification
    fields: list[ExtractedField]
    page_methods: list[str]
    history: list[FieldReviewRecord | VersionReviewRecord]
    more_history: bool
    corrections: dict[UUID, str]


class ReviewService:
    def __init__(self, db: Postgrest, workspace_id: UUID):
        self.governance = GovernanceRepository(db, workspace_id)
        self.extractions = DocumentExtractionRepository(db, workspace_id)
        self.classifications = DocumentClassificationRepository(db, workspace_id)
        self.reviews = DocumentExtractionReviewRepository(db, workspace_id)

    def read(self, document: UUID, version: UUID, page: int, history_page: int) -> ReviewPage:
        extraction = self.extractions.version(document, version)
        offset = (history_page - 1) * 100
        decisions = self.reviews.decisions(document, version, offset=offset)
        corrections = self.reviews.corrections(document, version, offset=offset)
        history: list[FieldReviewRecord | VersionReviewRecord] = [*decisions, *corrections]
        history.sort(key=lambda event: event.revision, reverse=True)
        fields = self.extractions.fields(document, version, offset=(page - 1) * 100)
        return ReviewPage(
            extraction=extraction,
            classification=self.classifications.get(document, version),
            fields=fields,
            corrections=self.reviews.replacements(
                document, version, [field.id for field in fields]
            ),
            page_methods=self.extractions.pages(document, version),
            history=history,
            more_history=max(len(decisions), len(corrections)) == 100,
        )

    def submit(self, document: UUID, review: FieldReview | VersionReview) -> int:
        if isinstance(review, FieldReview) and review.action == "corrected":
            field = self.extractions.field(document, review.extraction_id, review.fact_id)
            name = field.fact_type.split(".")[-1]
            if name == "candidate" or not isinstance(review.new_value, str):
                raise HTTPException(422, "Correct the original field using a text value.")
            data, valid = validate_value(
                name,
                {
                    "raw_value": review.new_value,
                    "source_locator": field.source_locator,
                    "extraction_method": "human",
                    "confidence_reason": "Review",
                },
            )
            if not valid:
                raise HTTPException(422, f"Invalid {name}. Check the format and decimal precision.")
            review = review.model_copy(update={"new_value": data["normalized_value"]})
        return self.reviews.append(document, review)
