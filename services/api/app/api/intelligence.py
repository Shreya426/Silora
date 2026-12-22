import asyncio
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.api.dependencies import Reviewer, private_response
from app.repositories.intelligence import IntelligenceRepository
from app.repositories.postgrest import Database
from app.schemas.intelligence import Run, Summary, Verdict, Window
from app.services.intelligence.network import path_between
from app.services.intelligence.runs import Runs

router = APIRouter(
    prefix="/workspaces/{workspace_id}/cases/{case_id}/intelligence",
    dependencies=[Depends(private_response)],
    tags=["Financial intelligence"],
)


def service(
    request: Request, workspace_id: UUID, case_id: UUID, access: Reviewer, db: Database
) -> Runs:
    return Runs(
        IntelligenceRepository(db, request.app.state.analysis_publisher, workspace_id, case_id)
    )


Service = Annotated[Runs, Depends(service)]


@router.get("")
def list_analysis_runs(service: Service) -> list[Summary]:
    return service.list_runs()


@router.post("")
async def analyse_case(window: Window, service: Service, request: Request) -> Run:
    slots = request.app.state.analysis_slots
    if slots.locked():
        raise HTTPException(429, "Analysis busy")
    async with slots:
        return await asyncio.to_thread(service.create, window)


@router.get("/{run_id}")
def read_analysis(run_id: UUID, service: Service) -> Run:
    return service.run(run_id)


@router.post("/{run_id}/reviews")
def review_finding(run_id: UUID, review: Verdict, service: Service) -> Run:
    return service.run(run_id, review)


@router.get("/{run_id}/path")
def explore_path(
    run_id: UUID,
    service: Service,
    source: Annotated[str, Query(max_length=100)],
    target: Annotated[str, Query(max_length=100)],
) -> list[str]:
    return path_between(service.run(run_id).analysis, source, target)
