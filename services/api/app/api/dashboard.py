from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import Access
from app.repositories.activity import ActivityRepository
from app.repositories.cases import CaseRepository
from app.repositories.postgrest import Database
from app.schemas.evidence import ActivityPage
from app.services.dashboard import Dashboard, DashboardService

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["Overview"])


def dashboard_service(db: Database, workspace_id: UUID) -> DashboardService:
    return DashboardService(ActivityRepository(db, workspace_id), CaseRepository(db, workspace_id))


Overview = Annotated[DashboardService, Depends(dashboard_service)]
Page = Annotated[int, Query(ge=1, le=100000)]


@router.get("/dashboard")
def dashboard(access: Access, service: Overview) -> Dashboard:
    return service.overview()


@router.get("/activity")
def workspace_activity(access: Access, service: Overview, page: Page = 1) -> ActivityPage:
    return service.timeline(None, page, 20)


@router.get("/cases/{case_id}/activity")
def case_activity(case_id: UUID, access: Access, service: Overview, page: Page = 1) -> ActivityPage:
    return service.timeline(case_id, page, 20)
