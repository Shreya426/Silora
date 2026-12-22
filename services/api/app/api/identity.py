from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel

from app.auth import Identity, Membership, current_user, require_workspace
from app.services.operations import diagnostic

router = APIRouter()


class Principal(BaseModel):
    user_id: UUID


@router.get("/me")
def me(user: Annotated[Identity, Depends(current_user)]) -> Principal:
    return Principal(user_id=user.user_id)


@router.get("/workspaces/{workspace_id}/membership")
def membership(member: Annotated[Membership, Depends(require_workspace())]) -> Membership:
    return member


@router.post("/render-failure", status_code=202)
async def render_failure(
    request: Request, user: Annotated[Identity, Depends(current_user)]
) -> Response:
    event = diagnostic(request.scope, 500, None)
    event.update(
        source="web",
        function_name="ErrorView",
        module_name="web.workspace",
        error_code="render",
        error_type="RenderFailure",
        error_statement="Workspace rendering failed",
    )
    request.app.state.diagnostics.submit(event)
    return Response(status_code=202)
