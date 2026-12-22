import hashlib
from uuid import UUID, uuid4

from fastapi import HTTPException

from app.auth import Membership
from app.repositories.cases import CaseRepository
from app.repositories.documents import DocumentRepository
from app.schemas.evidence import Document, DocumentPage
from app.services.file_validation import validate_original
from app.services.storage import DocumentStorageService, object_path


class DocumentService:
    def __init__(
        self, documents: DocumentRepository, cases: CaseRepository, storage: DocumentStorageService
    ):
        self.documents = documents
        self.cases = cases
        self.storage = storage

    def list_documents(self, case_id: UUID | None, page: int) -> DocumentPage:
        if case_id:
            self.cases.find(case_id)
        records, count = self.documents.list_documents(case_id, page, 15)
        return DocumentPage(
            items=[Document.model_validate(row) for row in records],
            page=page,
            page_size=15,
            total=count,
        )

    def upload(
        self,
        access: Membership,
        case_id: UUID,
        name: str,
        mime: str,
        content: bytes,
        category: str | None,
    ) -> Document:
        case = self.cases.find(case_id)
        if case["status"] in ("archived", "resolved"):
            raise HTTPException(409, "This case does not accept new evidence.")
        media_type = validate_original(name, mime, content)
        digest = hashlib.sha256(content).hexdigest()
        if self.documents.duplicate(case_id, digest):
            raise HTTPException(409, "This file is already attached to this case.")
        document_id = uuid4()
        path = object_path(
            access.workspace_id,
            case_id,
            document_id,
            access.user_id,
            digest,
            len(content),
            media_type,
            name,
        )
        self.storage.upload(path, content, media_type)
        try:
            row = self.documents.attach(
                {
                    "id": str(document_id),
                    "workspace_id": str(access.workspace_id),
                    "case_id": str(case_id),
                    "object_key": path,
                    "uploaded_by": str(access.user_id),
                    "original_name": name,
                    "media_type": media_type,
                    "size_bytes": len(content),
                    "sha256": digest,
                    "document_type": category,
                }
            )
        except HTTPException as error:
            # Only compensate a definite rejection. A timeout may follow a committed insert.
            if error.status_code < 500:
                self.storage.discard_unattached(path)
            raise
        return Document.model_validate(row)

    def metadata(self, document_id: UUID) -> Document:
        return Document.model_validate(self.documents.find(document_id))

    def download(self, workspace_id: UUID, document_id: UUID) -> tuple[Document, bytes]:
        row = self.documents.find(document_id)
        document = Document.model_validate(row)
        self.cases.find(document.case_id)
        key = object_path(
            workspace_id,
            document.case_id,
            document_id,
            document.uploaded_by,
            document.sha256,
            document.size_bytes,
            document.media_type,
            document.original_name,
        )
        if (
            document.workspace_id != workspace_id
            or document.id != document_id
            or row["object_key"] != key
        ):
            raise HTTPException(404, "Original unavailable.")
        return document, self.storage.download(key, document.sha256)
