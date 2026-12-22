from typing import Annotated
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, Form, Query, Request, Response, UploadFile

from app.api.dependencies import Access, Contributor
from app.repositories.cases import CaseRepository
from app.repositories.document_intelligence.document_processing_repository import (
    DocumentProcessingRepository,
)
from app.repositories.documents import DocumentRepository
from app.repositories.governance import GovernanceRepository
from app.repositories.postgrest import Database
from app.schemas.document_intelligence.jobs import DocumentSummary, SummaryRequest
from app.schemas.evidence import Document, DocumentPage
from app.services.documents import DocumentService
from app.services.file_validation import MAX_BYTES

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["Evidence"])


def document_service(request: Request, db: Database, workspace_id: UUID) -> DocumentService:
    return DocumentService(
        DocumentRepository(db, workspace_id),
        CaseRepository(db, workspace_id),
        request.app.state.storage,
    )


Documents = Annotated[DocumentService, Depends(document_service)]
Page = Annotated[int, Query(ge=1, le=100000)]


@router.get("/documents")
def workspace_documents(access: Access, documents: Documents, page: Page = 1) -> DocumentPage:
    return documents.list_documents(None, page)


@router.get("/cases/{case_id}/documents")
def case_documents(
    case_id: UUID, access: Access, documents: Documents, page: Page = 1
) -> DocumentPage:
    return documents.list_documents(case_id, page)


@router.post("/cases/{case_id}/documents", status_code=201)
def upload_document(
    case_id: UUID,
    access: Contributor,
    documents: Documents,
    file: UploadFile,
    category: Annotated[str | None, Form(max_length=64, pattern=r"^[\w .-]+$")] = None,
) -> Document:
    return documents.upload(
        access,
        case_id,
        file.filename or "",
        file.content_type or "",
        file.file.read(MAX_BYTES + 1),
        category,
    )


@router.get("/documents/{document_id}")
def document_details(document_id: UUID, access: Access, documents: Documents) -> Document:
    return documents.metadata(document_id)


@router.get("/documents/{document_id}/download")
def download_original(
    document_id: UUID, access: Access, documents: Documents, db: Database
) -> Response:
    GovernanceRepository(db, access.workspace_id).audit(document_id, None)
    document, content = documents.download(access.workspace_id, document_id)
    return Response(
        content,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": "attachment; filename*=UTF-8''"
            + quote(document.original_name, safe=""),
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/document-summaries")
def summaries(access: Access, db: Database, body: SummaryRequest) -> list[DocumentSummary]:
    return DocumentProcessingRepository(db, access.workspace_id).summaries(body.documents)
