from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.dependencies import private_response
from app.api.intelligence import Service as Intelligence
from app.api.reconciliation import Service as Ledger
from app.schemas.reconciliation import Contract
from app.services.investigations.contracts import Answer, Question, Turn
from app.services.investigations.notebook import Notebook

router = APIRouter(
    prefix="/workspaces/{workspace_id}/cases/{case_id}/investigations",
    dependencies=[Depends(private_response)],
    tags=["Investigations"],
)


class Entry(Contract):
    session: UUID
    objective: str
    status: str
    at: datetime


def notebook(request: Request, runs: Intelligence, ledger: Ledger) -> Notebook:
    return Notebook(
        runs, ledger, request.app.state.investigation_writer, request.app.state.synthetic_guidance
    )


Book = Annotated[Notebook, Depends(notebook)]


@router.get("", response_model=list[Entry])
def index(book: Book) -> object:
    return book.history(None)


@router.get("/{session}", response_model=list[Turn])
def history(session: UUID, book: Book) -> object:
    return book.history(session)


@router.post("")
async def ask(q: Question, book: Book, request: Request) -> Answer:
    slots = request.app.state.analysis_slots
    if slots.locked():
        raise HTTPException(429, "Analysis busy")
    async with slots:
        return await book.ask(q)
