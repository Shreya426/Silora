from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import Access, Admin, Contributor
from app.repositories.cases import CaseRepository
from app.repositories.postgrest import Database
from app.schemas.case import CaseChanges, CasePage, CaseQuery, CaseRecord, CreateCase
from app.services.cases import CaseService

router = APIRouter(prefix="/workspaces/{workspace_id}/cases", tags=["Cases"])


def case_service(db: Database, workspace_id: UUID) -> CaseService:
    return CaseService(CaseRepository(db, workspace_id), workspace_id, db.user_id)


Cases = Annotated[CaseService, Depends(case_service)]


@router.get("")
def list_cases(access: Access, query: Annotated[CaseQuery, Query()], cases: Cases) -> CasePage:
    return cases.list_cases(query)


@router.post("", status_code=201)
def create_case(access: Contributor, details: CreateCase, cases: Cases) -> CaseRecord:
    return cases.create(details)


@router.get("/{case_id}")
def get_case(case_id: UUID, access: Access, cases: Cases) -> CaseRecord:
    return cases.get(case_id)


@router.patch("/{case_id}")
def edit_case(case_id: UUID, access: Admin, changes: CaseChanges, cases: Cases) -> CaseRecord:
    return cases.change(case_id, changes)


@router.post("/{case_id}/archive")
def archive_case(case_id: UUID, access: Admin, cases: Cases) -> CaseRecord:
    return cases.change(case_id, CaseChanges(status="archived"), "archive")


@router.post("/{case_id}/reopen")
def reopen_case(case_id: UUID, access: Admin, cases: Cases) -> CaseRecord:
    return cases.change(case_id, CaseChanges(status="open"), "reopen")
