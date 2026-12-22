from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import Access, Reviewer, private_response
from app.api.document_processing import Jobs
from app.api.documents import Documents
from app.repositories.governance import GovernanceRepository
from app.repositories.postgrest import Database
from app.schemas.document_intelligence.extraction import ExtractionVersion
from app.schemas.document_intelligence.jobs import ProcessingAttempt
from app.schemas.document_intelligence.review import FieldReview, VersionReview
from app.schemas.governance import PrivacyPreview, Resolution, Standardization
from app.services.document_intelligence.review import ReviewPage, ReviewService

router = APIRouter(
    dependencies=[Depends(private_response)],
    prefix="/workspaces/{workspace_id}/documents/{document_id}",
    tags=["Extraction review"],
)


def service(db: Database, workspace_id: UUID) -> ReviewService:
    return ReviewService(db, workspace_id)


Reviews = Annotated[ReviewService, Depends(service)]
Page = Annotated[int, Query(ge=1, le=10000)]


@router.get("/processing-jobs/{job_id}/attempts")
def attempts(
    document_id: UUID, job_id: UUID, access: Access, documents: Documents, jobs: Jobs
) -> list[ProcessingAttempt]:
    documents.metadata(document_id)
    return jobs.attempts(document_id, job_id)


@router.get("/extractions")
def versions(
    document_id: UUID, access: Access, documents: Documents, reviews: Reviews, page: Page = 1
) -> list[ExtractionVersion]:
    documents.metadata(document_id)
    return reviews.extractions.versions(document_id, offset=(page - 1) * 50)


@router.get("/extractions/{extraction_id}")
def details(
    document_id: UUID,
    extraction_id: UUID,
    access: Access,
    documents: Documents,
    reviews: Reviews,
    page: Page = 1,
    history_page: Page = 1,
) -> ReviewPage:
    documents.metadata(document_id)
    reviews.governance.audit(document_id, extraction_id)
    return reviews.read(document_id, extraction_id, page, history_page)


@router.post("/reviews")
def review(
    document_id: UUID,
    body: FieldReview | VersionReview,
    access: Reviewer,
    documents: Documents,
    reviews: Reviews,
) -> int:
    documents.metadata(document_id)
    return reviews.submit(document_id, body)


def governance_repository(db: Database, workspace_id: UUID) -> GovernanceRepository:
    return GovernanceRepository(db, workspace_id)


Governance = Annotated[GovernanceRepository, Depends(governance_repository)]


@router.get("/extractions/{extraction_id}/privacy")
def preview(
    document_id: UUID, extraction_id: UUID, access: Reviewer, repository: Governance
) -> PrivacyPreview:
    return repository.preview(document_id, extraction_id)


@router.get("/extractions/{extraction_id}/standardization")
def standardized(
    document_id: UUID, extraction_id: UUID, access: Reviewer, repository: Governance
) -> Standardization:
    return repository.standardization(document_id, extraction_id)


@router.post("/extractions/{extraction_id}/resolutions")
def resolve(
    document_id: UUID,
    extraction_id: UUID,
    decision: Resolution,
    access: Reviewer,
    repository: Governance,
) -> int:
    return repository.resolve(document_id, extraction_id, decision)
