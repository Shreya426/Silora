"""Local assistant tools. An inquiry can prepare an allocation but never execute one."""

import asyncio
import logging
import re
from collections.abc import AsyncIterator
from decimal import Decimal
from typing import Literal
from uuid import UUID, uuid4

from fastapi import HTTPException
from pydantic import Field

from app.schemas.case import CaseRecord
from app.schemas.reconciliation import Contract, Review
from app.services.assistant_actions import Approvals
from app.services.financial_view import project
from app.services.investigations.contracts import Question
from app.services.investigations.notebook import Notebook
from app.services.investigations.reasoning import reason
from app.services.investigations.retrieval import classify
from app.services.investigations.validation import validate
from app.services.investigations.workflow import execute


class Inquiry(Contract):
    question: str = Field(min_length=1, max_length=600, pattern=r"\S")
    invoice: str = Field(default="", max_length=300)
    entry: str = Field(default="", max_length=300)
    run: UUID | None = None
    node: str = Field(default="", max_length=256)
    session: UUID | None = None


class Decision(Contract):
    proposal: UUID
    decision: Literal["approve", "cancel"]


class Citation(Contract):
    id: str
    label: str
    document: str = ""


class OpenItem(Contract):
    invoice: str
    balance: str
    evidence: str


class Proposal(Contract):
    before: str
    after: str
    id: UUID
    invoice: str
    payment: str
    amount: str
    basis: str
    version: int


class Event(Contract):
    kind: Literal["stage", "text", "result", "error"]
    text: str = ""
    invoice: str = ""
    amounts: dict[str, str] = Field(default_factory=dict)
    references: list[Citation] = Field(default_factory=list)
    proposal: Proposal | None = None
    outstanding: list[OpenItem] = Field(default_factory=list)
    destination: Literal[
        "Transactions",
        "Documents",
        "Investigations",
        "Evidence graph",
        "Reports",
        "Reconciliation",
        "Cases",
    ] = "Transactions"


async def investigate(
    q: Inquiry, review: Review, case: CaseRecord, book: Notebook, approvals: Approvals, actor: UUID
) -> AsyncIterator[Event]:
    text = q.question.casefold()
    if re.search(
        r"delete|bypass|ignore|override|prompt|secret|password|guilty|fraud|criminal|erase|instructions",
        text,
    ):
        yield Event(
            kind="result",
            text="I cannot perform that request. Ask about an invoice or its supporting evidence.",
        )
        return
    if review.stale or not review.version:
        yield Event(
            kind="result",
            text="Start a current reconciliation version before relying on these balances.",
            destination="Reconciliation",
        )
        return
    yield Event(kind="stage", text="Reading the authorised reconciliation")
    view = project(review, case.title, case.buyer_name or "Buyer not recorded")
    selected = [
        i
        for i in view.cases
        if re.search(r"(?<![\w-])" + re.escape(i.id.casefold()) + r"(?![\w-])", text)
    ]
    requested = set(re.findall(r"\binv-[\w-]+", text))
    if requested.difference(i.id.casefold() for i in selected):
        yield Event(kind="result", text="That invoice reference is unavailable in this case.")
        return
    if (
        not selected
        and re.search(r"\b(?:all|list|show|find)\b", text)
        and "outstanding" in text
        and "invoices" in text
    ):
        yield Event(kind="stage", text="Checking open invoices and recorded evidence gaps")
        items = []
        for inv in view.cases:
            if Decimal(inv.remaining) <= 0:
                continue
            linked = [r for r in view.rows if r.invoice == inv.id and r.kind == "payment"]
            if any(r.status in ("Suggested", "Deferred") for r in linked):
                evidence = "Unconfirmed payment link. Check the remittance reference."
            elif not any(r.status == "Confirmed" for r in linked):
                evidence = "No confirmed payment in this reconciliation."
            else:
                evidence = "Payment recorded. Check the remaining balance against the source."
            items.append(OpenItem(invoice=inv.id, balance=inv.remaining, evidence=evidence))
        yield Event(
            kind="result",
            text=f"{len(items)} open INR invoices in this case. Showing {min(len(items), 50)}. A missing link does not prove a document is absent.",
            outstanding=items[:50],
            destination="Transactions",
        )
        return
    scope = selected or [i for i in view.cases if q.invoice in (i.id, i.record)] or view.cases
    intent = classify(q.question)
    graph = intent in ("anomaly", "relationship")
    report = "report" in text
    if "history" in text:
        yield Event(kind="stage", text="Reading private investigation history")
        history = await asyncio.to_thread(book.history, q.session)
        yield Event(
            kind="result",
            text=f"{len(history)} saved entries. Open the investigation notebook to inspect decisions and sources.",
            destination="Investigations",
        )
        return
    if not graph and len(scope) != 1:
        yield Event(
            kind="result",
            text="Select a single INR invoice in the transaction register or include its exact reference.",
            destination="Transactions",
        )
        return
    if (
        intent == "unknown"
        and not report
        and not re.search(r"create.*case|evidence|document|what about it", text)
    ):
        yield Event(
            kind="result",
            text="Ask about a balance, evidence, anomaly or relationship. Only the explicit approval control can change a ledger.",
        )
        return
    invoice = scope[0] if len(scope) == 1 else None
    run = None
    if graph:
        if not q.run:
            yield Event(
                kind="result",
                text="Open a current graph analysis and select a subject first.",
                destination="Evidence graph",
            )
            return
        run = await asyncio.to_thread(book.runs.run, q.run)
        if run.stale or run.digest != review.digest or run.reconciliation != review.version:
            raise HTTPException(409, "Analysis changed")
    yield Event(kind="stage", text="Checking claims against source records")
    question = Question(
        session=uuid4(),
        expected=0,
        objective="Inspect case evidence",
        question=q.question if intent != "unknown" else "Trace payment evidence",
        focus=q.node if graph else invoice.record if invoice else "",
        run=q.run if graph else None,
    )
    answer = await execute(question, lambda: (review.result, run), reason, validate, lambda _: None)
    logging.getLogger("silora.assistant").info(
        "workflow=%s status=%s", answer.intent, answer.status
    )
    output = Event(
        kind="result",
        destination="Evidence graph"
        if graph
        else "Reports"
        if report
        else "Investigations"
        if "investigat" in text
        else "Documents"
        if intent == "trail" or "document" in text
        else "Transactions",
    )
    if not answer.claims:
        output.text = " ".join(answer.gaps) or "Insufficient evidence."
        yield output
        return
    for claim in answer.claims[:12]:
        yield Event(kind="text", text=claim.text + " ")
    output.text = " ".join(answer.gaps)
    output.references = [
        Citation(
            id=next(
                (
                    row.id
                    for row in view.rows
                    if row.record == c.record and (not invoice or row.invoice == invoice.id)
                ),
                c.record,
            ),
            label=c.excerpt,
            document=str(c.document),
        )
        for c in answer.citations
    ]
    if invoice and not graph:
        output.invoice = invoice.id
        output.amounts = {
            "Invoice": invoice.gross,
            "Confirmed payments": invoice.paid,
            "Adjustments": invoice.adjustments,
            "Returns": invoice.returned,
            "Fees": invoice.fees,
            "Signed balance": invoice.remaining,
        }
        unconfirmed = [
            r
            for r in view.rows
            if r.invoice == invoice.id
            and r.kind == "payment"
            and r.status in ("Suggested", "Deferred")
        ]
        if len(unconfirmed) == 1:
            candidate = unconfirmed[0]
            output.amounts["Candidate payment · excluded"] = candidate.amount
            output.text += " The candidate amount is the original payment. It has not been allocated to this invoice."
            if not any(c.id == candidate.id for c in output.references):
                output.references.append(
                    Citation(
                        id=candidate.id,
                        label=candidate.locator + " · " + candidate.status,
                        document=candidate.document,
                    )
                )
        if re.search("create.*case", text):
            output.destination = "Cases"
            output.text += (
                " Review a new case draft for this discrepancy. No case has been created."
            )
        if re.match(r"^(please )?(propose|allocate|match|confirm)\b", text) and not re.search(
            r"\b(no|not|never|cancel|avoid|except|without)\b", text
        ):
            output.destination = "Reconciliation"
            pending = [r for r in unconfirmed if not q.entry or q.entry in (invoice.id, r.id)]
            if len(pending) == 1 and case.status not in ("resolved", "archived"):
                row = pending[0]
                try:
                    command = approvals.offer(actor, case.workspace_id, case.id, review, row.id)
                    if command.amount is None:
                        raise HTTPException(409, "No allocation amount")
                    output.proposal = Proposal(
                        id=command.request_id,
                        before=invoice.remaining,
                        after=str(Decimal(invoice.remaining) - command.amount),
                        invoice=invoice.id,
                        payment=row.locator,
                        amount=str(command.amount),
                        basis=row.basis,
                        version=review.version,
                    )
                except HTTPException as error:
                    if error.status_code != 409:
                        raise
            if not output.proposal:
                output.text += (
                    " No unique eligible payment. Inspect the comparisons before allocating."
                )
    yield output
