"""Short-lived, single-use approval handles. A restart invalidates pending requests."""

from dataclasses import dataclass
from decimal import Decimal
from threading import Lock
from time import monotonic
from uuid import UUID, uuid4

from fastapi import HTTPException

from app.schemas.reconciliation import Command, Review
from app.services.reconciliation.review import ReconciliationService


@dataclass(frozen=True)
class Pending:
    actor: UUID
    workspace: UUID
    case: UUID
    command: Command
    expiry: float


class Approvals:
    def __init__(self) -> None:
        self.pending: dict[UUID, Pending] = {}
        self.lock = Lock()

    def offer(
        self, actor: UUID, workspace: UUID, case: UUID, review: Review, target: str
    ) -> Command:
        pair = next((p for p in review.result.candidates if p.id == target), None)
        if not pair or not pair.eligible or pair.conflicts or review.stale or not review.version:
            raise HTTPException(409, "Review required")
        prior = review.result.decisions.get(target)
        source = next(r for r in review.result.records if r.id == pair.event)
        invoice = next(r for r in review.result.records if r.id == pair.invoice)
        if (
            (prior and prior.action != "defer")
            or source.kind != "payment"
            or source.currency != "INR"
            or invoice.currency != "INR"
        ):
            raise HTTPException(409, "Review required")
        balances = {b.record: b.remaining for b in review.result.balances}
        amount = min(balances[pair.invoice] or Decimal(0), balances[pair.event] or Decimal(0))
        if amount <= 0:
            raise HTTPException(409, "No allocatable amount")
        command = Command(
            request_id=uuid4(),
            version=review.version,
            digest=review.digest,
            action="confirm",
            target=target,
            amount=amount,
            note="Explicitly approved in Silora AI",
        )
        with self.lock:
            now = monotonic()
            self.pending = {k: v for k, v in self.pending.items() if v.expiry > now}
            if len(self.pending) >= 1024:
                raise HTTPException(429, "Busy")
            self.pending[command.request_id] = Pending(actor, workspace, case, command, now + 300)
        return command

    def decide(
        self,
        key: UUID,
        actor: UUID,
        workspace: UUID,
        case: UUID,
        ledger: ReconciliationService,
        approve: bool,
    ) -> int:
        with self.lock:
            item = self.pending.get(key)
            if (
                not item
                or item.expiry <= monotonic()
                or (item.actor, item.workspace, item.case) != (actor, workspace, case)
            ):
                raise HTTPException(409, "Proposal unavailable")
            del self.pending[key]
        if not approve:
            return 0
        updated = ledger.review(item.command)
        if not any(h.command.request_id == key and h.actor == actor for h in updated.history):
            raise HTTPException(409, "Check history")
        return updated.version
