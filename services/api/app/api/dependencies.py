"""Workspace access policies and cache controls shared by route modules."""

from typing import Annotated

from fastapi import Depends, Response

from app.auth import Membership, require_workspace

Access = Annotated[Membership, Depends(require_workspace())]
Admin = Annotated[Membership, Depends(require_workspace("admin", "owner"))]
Contributor = Annotated[Membership, Depends(require_workspace("admin", "owner", "member"))]
Reviewer = Annotated[Membership, Depends(require_workspace("owner", "admin", "reviewer"))]


def private_response(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store"
