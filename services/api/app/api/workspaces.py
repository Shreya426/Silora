from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from app.api.dependencies import Access, Admin
from app.auth import current_user
from app.repositories.postgrest import Database
from app.repositories.workspaces import WorkspaceRepository
from app.schemas.workspace import Member, MembershipChange, Workspace, WorkspaceInput
from app.services.sahya import edition
from app.services.workspaces import WorkspaceService

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


def service(db: Database) -> WorkspaceService:
    return WorkspaceService(WorkspaceRepository(db))


Workspaces = Annotated[WorkspaceService, Depends(service)]


@router.get("")
def list_workspaces(workspaces: Workspaces) -> list[Workspace]:
    return workspaces.list_mine()


@router.post("", status_code=201)
def create_workspace(details: WorkspaceInput, workspaces: Workspaces) -> Workspace:
    return workspaces.create(details)


@router.get("/sahya", dependencies=[Depends(current_user)])
def reference_workspace() -> Response:
    return Response(
        edition(), media_type="application/json", headers={"Cache-Control": "private, no-store"}
    )


@router.get("/{workspace_id}")
def workspace_details(access: Access, workspaces: Workspaces) -> Workspace:
    return workspaces.details(access)


@router.patch("/{workspace_id}")
def update_workspace(access: Admin, changes: WorkspaceInput, workspaces: Workspaces) -> Workspace:
    return workspaces.details(access, changes)


@router.get("/{workspace_id}/members")
def workspace_members(access: Access, workspaces: Workspaces) -> list[Member]:
    return workspaces.members(access)


@router.patch("/{workspace_id}/members/{user_id}")
def change_membership(
    access: Admin, user_id: UUID, changes: MembershipChange, workspaces: Workspaces
) -> Member:
    return workspaces.update_member(access, user_id, changes)
