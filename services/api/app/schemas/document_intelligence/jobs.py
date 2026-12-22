from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

PipelineVersion = Annotated[str, Field(pattern=r"^[A-Za-z0-9._-]{1,100}$")]
JobStatus = Literal[
    "pending", "processing", "completed", "partially_completed", "failed", "cancelled"
]


class ProcessingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_key: UUID
    pipeline_version: PipelineVersion


class ProcessingJob(ProcessingRequest):
    id: UUID
    workspace_id: UUID
    case_id: UUID
    document_id: UUID
    requested_by: UUID
    source_sha256: str = Field(pattern="^[a-f0-9]{64}$")
    status: JobStatus
    attempt_count: int = Field(ge=0)
    max_attempts: int = Field(ge=1, le=10)
    next_attempt_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    error_code: str | None
    created_at: datetime
    updated_at: datetime

    @model_validator(mode="after")
    def validate_lifecycle(self) -> Self:
        if self.attempt_count > self.max_attempts or (
            self.status == "pending" and self.attempt_count == self.max_attempts
        ):
            raise ValueError("Invalid attempt budget")
        if (self.started_at is None) != (self.attempt_count == 0) or (
            self.status not in ("pending", "cancelled") and not self.attempt_count
        ):
            raise ValueError("Invalid start time")
        if (self.finished_at is None) != (self.status in ("pending", "processing")) or (
            self.status == "failed" and not self.error_code
        ):
            raise ValueError("Invalid terminal state")
        return self


class ProcessingAttempt(BaseModel):
    id: UUID
    job_id: UUID
    workspace_id: UUID
    case_id: UUID
    document_id: UUID
    attempt_number: int = Field(gt=0)
    outcome: (
        Literal["completed", "partially_completed", "failed", "cancelled", "expired", "retry"]
        | None
    )
    error_code: str | None
    started_at: datetime
    finished_at: datetime | None
    created_at: datetime
    updated_at: datetime


class SummaryRequest(BaseModel):
    documents: list[UUID] = Field(min_length=1, max_length=15)


class DocumentSummary(BaseModel):
    document_id: UUID
    job_id: UUID | None
    status: JobStatus | None
    requested_by: UUID | None
    attempt_count: int | None
    max_attempts: int | None
    error_code: str | None
    next_attempt_at: datetime | None
    category: str | None
    version: int | None
    result_status: JobStatus | None
