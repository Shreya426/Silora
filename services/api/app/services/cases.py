from uuid import UUID

from fastapi import HTTPException

from app.repositories.cases import CaseRepository
from app.schemas.case import CaseChanges, CasePage, CaseQuery, CaseRecord, CreateCase


def validate_transition(current: str, target: str, operation: str) -> None:
    if current == "archived":
        raise HTTPException(409, "Archived cases are read-only.")
    if operation == "reopen":
        if current != "resolved":
            raise HTTPException(409, "Only resolved cases can be reopened.")
        return
    if operation == "archive":
        return
    if current == "resolved":
        raise HTTPException(409, "Reopen the case before editing.")
    if target == "archived":
        raise HTTPException(409, "Use the archive action.")
    if (current == "draft" and target not in ("draft", "open")) or (
        current != "draft" and target == "draft"
    ):
        raise HTTPException(
            409, "Drafts must be opened before investigation. Open cases cannot return to draft."
        )


class CaseService:
    def __init__(self, repository: CaseRepository, workspace_id: UUID, user_id: UUID):
        self.repository = repository
        self.workspace_id = workspace_id
        self.user_id = user_id

    def list_cases(self, query: CaseQuery) -> CasePage:
        records, total = self.repository.list_cases(query)
        return CasePage(
            items=[CaseRecord.model_validate(r) for r in records],
            total=total,
            page=query.page,
            page_size=query.page_size,
        )

    def get(self, case_id: UUID) -> CaseRecord:
        return CaseRecord.model_validate(self.repository.find(case_id))

    def create(self, details: CreateCase) -> CaseRecord:
        if details.status in ("resolved", "archived"):
            raise HTTPException(422, "Start with a draft or an active case.")
        values = details.model_dump(mode="json", exclude_none=True)
        values.update(workspace_id=str(self.workspace_id), created_by=str(self.user_id))
        return CaseRecord.model_validate(self.repository.create(values))

    def change(self, case_id: UUID, changes: CaseChanges, operation: str = "edit") -> CaseRecord:
        previous = self.repository.find(case_id)
        validate_transition(previous["status"], changes.status or previous["status"], operation)
        return CaseRecord.model_validate(
            self.repository.update(
                case_id, previous["updated_at"], changes.model_dump(mode="json", exclude_unset=True)
            )
        )
