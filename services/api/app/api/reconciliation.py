from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from app.api.cases import Cases
from app.api.dependencies import Reviewer, private_response
from app.repositories.postgrest import Database
from app.repositories.reconciliation import ReconciliationRepository
from app.schemas.reconciliation import Command, Review
from app.services.financial_view import FinancialView, project
from app.services.reconciliation.review import ReconciliationService

router = APIRouter(
    prefix="/workspaces/{workspace_id}/cases/{case_id}/reconciliation",
    dependencies=[Depends(private_response)],
    tags=["Reconciliation"],
)


def service(
    request: Request, workspace_id: UUID, case_id: UUID, access: Reviewer, db: Database
) -> ReconciliationService:
    return ReconciliationService(
        ReconciliationRepository(db, request.app.state.version_writer, workspace_id, case_id)
    )


Service = Annotated[ReconciliationService, Depends(service)]


@router.get("")
def reconciliation(service: Service) -> Review:
    return service.review()


@router.post("")
def decide_reconciliation(command: Command, service: Service) -> Review:
    return service.review(command)


@router.get("/financial-view")
def financial_view(case_id: UUID, service: Service, cases: Cases) -> FinancialView:
    case = cases.get(case_id)
    return project(service.review(), case.title, case.buyer_name or "Buyer not recorded")
