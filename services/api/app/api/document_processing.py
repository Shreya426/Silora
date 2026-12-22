from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.api.dependencies import Access, Contributor
from app.api.documents import Documents
from app.repositories.document_intelligence.document_processing_repository import (
    DocumentProcessingRepository,
)
from app.repositories.postgrest import Database
from app.schemas.document_intelligence.jobs import ProcessingJob, ProcessingRequest
from app.schemas.document_intelligence.processing import (
    PIPELINE_VERSION,
    JobReference,
    StartProcessing,
)

router = APIRouter(
    prefix="/workspaces/{workspace_id}/documents/{document_id}", tags=["Document processing"]
)


def processing_repository(db: Database, workspace_id: UUID) -> DocumentProcessingRepository:
    return DocumentProcessingRepository(db, workspace_id)


Jobs = Annotated[DocumentProcessingRepository, Depends(processing_repository)]


@router.post("/process", status_code=202)
def start_processing(
    document_id: UUID,
    body: StartProcessing,
    access: Contributor,
    documents: Documents,
    jobs: Jobs,
    request: Request,
) -> JobReference:
    original = documents.metadata(document_id)
    if (
        original.original_name.rsplit(".", 1)[-1].lower()
        not in request.app.state.processing_formats
    ):
        raise HTTPException(415, "This file format is available for storage only.")
    return JobReference(
        job_id=jobs.enqueue(
            document_id,
            ProcessingRequest(request_key=body.request_key, pipeline_version=PIPELINE_VERSION),
        )
    )


@router.get("/processing-status")
def processing_status(
    document_id: UUID, access: Access, jobs: Jobs, documents: Documents
) -> ProcessingJob | None:
    documents.metadata(document_id)
    return next(iter(jobs.history(document_id)), None)


@router.get("/processing-history")
def processing_history(
    document_id: UUID,
    access: Access,
    jobs: Jobs,
    documents: Documents,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
) -> list[ProcessingJob]:
    documents.metadata(document_id)
    return jobs.history(document_id, offset=(page - 1) * 50)


@router.post("/processing-jobs/{job_id}/cancel")
def cancel_processing(document_id: UUID, job_id: UUID, access: Access, jobs: Jobs) -> JobReference:
    return JobReference(job_id=jobs.cancel(document_id, job_id))
