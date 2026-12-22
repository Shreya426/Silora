from uuid import UUID

from app.repositories.postgrest import Postgrest
from app.schemas.document_intelligence.jobs import (
    DocumentSummary,
    ProcessingAttempt,
    ProcessingJob,
    ProcessingRequest,
)


class DocumentProcessingRepository:
    def __init__(self, db: Postgrest, workspace_id: UUID):
        self.db = db
        self.workspace_id = workspace_id

    def enqueue(self, document_id: UUID, request: ProcessingRequest) -> UUID:
        result, _ = self.db.send(
            "POST",
            "rpc/enqueue_document",
            {},
            {
                "p_workspace": str(self.workspace_id),
                "p_document": str(document_id),
                "p_request": str(request.request_key),
                "p_pipeline": request.pipeline_version,
            },
        )
        return UUID(result)

    def cancel(self, document_id: UUID, job_id: UUID) -> UUID:
        result, _ = self.db.send(
            "POST",
            "rpc/cancel_document_processing",
            {},
            {
                "p_workspace": str(self.workspace_id),
                "p_document": str(document_id),
                "p_job": str(job_id),
            },
        )
        return UUID(result)

    def history(self, document_id: UUID, *, offset: int = 0) -> list[ProcessingJob]:
        rows = self.db.rows(
            "document_processing_jobs",
            {
                "workspace_id": f"eq.{self.workspace_id}",
                "document_id": f"eq.{document_id}",
                "select": ",".join(ProcessingJob.model_fields),
                "order": "created_at.desc,id.desc",
                "limit": "50",
                "offset": str(offset),
            },
        )
        return [ProcessingJob.model_validate(row) for row in rows]

    def attempts(self, document_id: UUID, job_id: UUID) -> list[ProcessingAttempt]:
        rows = self.db.rows(
            "document_processing_attempts",
            {
                "workspace_id": f"eq.{self.workspace_id}",
                "document_id": f"eq.{document_id}",
                "job_id": f"eq.{job_id}",
                "select": ",".join(ProcessingAttempt.model_fields),
                "order": "attempt_number.asc",
            },
        )
        return [ProcessingAttempt.model_validate(row) for row in rows]

    def summaries(self, ids: list[UUID]) -> list[DocumentSummary]:
        rows, _ = self.db.send(
            "POST",
            "rpc/document_summaries",
            {},
            {"p_workspace": str(self.workspace_id), "p_documents": list(map(str, ids))},
        )
        return [DocumentSummary.model_validate(row) for row in rows]
