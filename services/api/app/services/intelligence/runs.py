from uuid import UUID

from fastapi import HTTPException
from pydantic import TypeAdapter

from app.repositories.intelligence import IntelligenceRepository
from app.schemas.intelligence import Binding, Run, Summary, Verdict, Window
from app.schemas.reconciliation import Command, Inputs
from app.services.reconciliation.settlement import reconcile

from .analysis import analyse


class Runs:
    def __init__(self, repo: IntelligenceRepository):
        self.repo = repo

    def list_runs(self) -> list[Summary]:
        return TypeAdapter(list[Summary]).validate_python(self.repo.state()["runs"])

    def run(self, key: UUID, review: Verdict | None = None) -> Run:
        return Run.model_validate(self.repo.state(key, review))

    def create(self, window: Window) -> Run:
        state = self.repo.state()
        if state["stale"] or not state["version"]:
            raise HTTPException(409, "Start a current reconciliation version before analysing.")
        for old in TypeAdapter(list[Summary]).validate_python(state["runs"]):
            if not old.stale and old.window == window:
                return self.run(old.id)
        try:
            inputs = Inputs.model_validate(state["inputs"])
            decisions = TypeAdapter(dict[str, Command]).validate_python(state["decisions"])
            bindings = TypeAdapter(list[Binding]).validate_python(state["bindings"])
            result = analyse(window, inputs, reconcile(inputs, decisions), bindings)
        except (ValueError, ArithmeticError):
            raise HTTPException(
                422, "Review source fields and case limits before analysing."
            ) from None
        return self.run(self.repo.save(result, state["version"], state["digest"]))
