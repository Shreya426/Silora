import asyncio
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from pydantic import TypeAdapter

from app.repositories.investigations import InvestigationWriter
from app.schemas.intelligence import Run
from app.schemas.reconciliation import Snapshot
from app.services.intelligence.runs import Runs
from app.services.reconciliation.review import ReconciliationService

from .contracts import Answer, Question, Turn
from .provider import Guidance
from .reasoning import reason
from .validation import validate
from .workflow import execute


class Notebook:
    def __init__(
        self,
        runs: Runs,
        ledger: ReconciliationService,
        writer: InvestigationWriter,
        guidance: Guidance | None = None,
    ):
        self.guidance = guidance
        self.runs = runs
        self.ledger = ledger
        self.writer = writer

    def history(self, session: UUID | None) -> Any:
        repo = self.runs.repo
        return repo.db.send(
            "POST",
            "rpc/investigation_history",
            {},
            {**repo.scope, "p_session": str(session) if session else None},
        )[0]

    async def ask(self, q: Question) -> Answer:
        previous = (
            TypeAdapter(list[Turn]).validate_python(
                await asyncio.to_thread(self.history, q.session)
            )
            if q.expected
            else []
        )
        if (
            len(previous) != q.expected
            or previous
            and (
                previous[-1].answer.status == "closed"
                or previous[-1].request.objective != q.objective
            )
        ):
            raise HTTPException(409, "Reload the investigation before asking.")
        review = await asyncio.to_thread(self.ledger.review)
        if review.stale or not review.version:
            raise HTTPException(409, "Start a current reconciliation first.")
        run = await asyncio.to_thread(self.runs.run, q.run) if q.run else None
        if run and (
            run.digest != review.digest or run.reconciliation != review.version or run.stale
        ):
            raise HTTPException(409, "Refresh the analysis.")

        if (
            previous
            and not q.focus
            and q.question.casefold()
            .strip(" ?.")
            .startswith(
                (
                    "what about it",
                    "what else",
                    "what is missing",
                    "what evidence",
                    "how much remains",
                    "why was it",
                    "trace it",
                )
            )
        ):
            last = next((turn for turn in reversed(previous) if turn.request.action == "ask"), None)
            if (
                last
                and not last.stale
                and last.version == review.version
                and last.digest == review.digest
                and last.request.run == q.run
                and last.review_count == (len(run.decisions) if run else 0)
            ):
                q = q.model_copy(
                    update={"focus": last.answer.subject, "target": last.answer.destination}
                )

        def load() -> tuple[Snapshot, Run | None]:
            return review.result, run

        def save(answer: Answer) -> None:
            repo = self.runs.repo
            self.writer.append(
                repo.scope,
                repo.db.user_id,
                {
                    "p_version": review.version,
                    "p_digest": review.digest,
                    "p_reviews": len(run.decisions) if run else 0,
                    "p_request": q.model_dump(mode="json"),
                    "p_answer": answer.model_dump(mode="json"),
                },
            )

        return await execute(q, load, reason, validate, save, self.guidance)
