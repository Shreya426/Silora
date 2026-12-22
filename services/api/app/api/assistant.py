import asyncio
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.api.cases import Cases
from app.api.dependencies import Reviewer
from app.api.investigations import Book
from app.api.reconciliation import Service
from app.services.assistant import Decision, Event, Inquiry, investigate
from app.services.assistant_actions import Approvals

router = APIRouter(
    prefix="/workspaces/{workspace_id}/cases/{case_id}/assistant", tags=["Assistant"]
)


@router.post("")
async def stream(
    q: Inquiry, case_id: UUID, book: Book, actor: Reviewer, cases: Cases, request: Request
) -> StreamingResponse:
    slots = request.app.state.analysis_slots
    if slots.locked():
        raise HTTPException(429, "Analysis busy")
    case = await asyncio.to_thread(cases.get, case_id)

    async def events() -> AsyncIterator[str]:
        async with slots:
            try:
                async with asyncio.timeout(40):
                    yield (
                        Event(kind="stage", text="Retrieving case records").model_dump_json() + "\n"
                    )
                    review = await asyncio.to_thread(book.ledger.review)
                    async for event in investigate(
                        q, review, case, book, request.app.state.approvals, actor.user_id
                    ):
                        yield event.model_dump_json() + "\n"
            except (HTTPException, ValueError, TimeoutError, ArithmeticError):
                yield (
                    Event(
                        kind="error",
                        text="Unable to validate the current evidence. Refresh and retry.",
                    ).model_dump_json()
                    + "\n"
                )

    return StreamingResponse(
        events(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "private, no-store", "X-Accel-Buffering": "no"},
    )


@router.post("/decision")
def decision(
    body: Decision,
    workspace_id: UUID,
    case_id: UUID,
    actor: Reviewer,
    ledger: Service,
    cases: Cases,
    request: Request,
) -> dict[str, int]:
    if body.decision == "approve" and cases.get(case_id).status in ("archived", "resolved"):
        raise HTTPException(409, "Case locked")
    approvals: Approvals = request.app.state.approvals
    version = approvals.decide(
        body.proposal, actor.user_id, workspace_id, case_id, ledger, body.decision == "approve"
    )
    return {"version": version}
