from uuid import UUID

from fastapi import HTTPException

from app.auth import Membership
from app.repositories.workspaces import WorkspaceRepository
from app.schemas.workspace import Member, MembershipChange, Workspace, WorkspaceInput


class WorkspaceService:
    def __init__(self, repository: WorkspaceRepository):
        self.repository = repository

    def list_mine(self) -> list[Workspace]:
        return [Workspace.model_validate(row) for row in self.repository.available()]

    def create(self, details: WorkspaceInput) -> Workspace:
        target = self.repository.create(details.model_dump())
        return Workspace(id=target, role="owner", **details.model_dump())

    def details(self, access: Membership, changes: WorkspaceInput | None = None) -> Workspace:
        row = self.repository.details(
            access.workspace_id, changes.model_dump(exclude_unset=True) if changes else None
        )
        return Workspace.model_validate(dict(row, role=access.role))

    def members(self, access: Membership) -> list[Member]:
        return [Member.model_validate(m) for m in self.repository.members(access.workspace_id)]

    def update_member(self, access: Membership, user_id: UUID, change: MembershipChange) -> Member:
        if user_id == access.user_id or (access.role != "owner" and change.role == "admin"):
            raise HTTPException(403, "You cannot make that membership change.")
        return Member.model_validate(
            self.repository.update_member(
                access.workspace_id, user_id, change.model_dump(exclude_none=True)
            )
        )
