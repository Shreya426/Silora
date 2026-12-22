from fastapi import HTTPException
from pydantic import TypeAdapter

from app.repositories.reconciliation import ReconciliationRepository
from app.schemas.reconciliation import Command, History, Inputs, Review

from . import ReviewError
from .settlement import reconcile


class ReconciliationService:
    def __init__(self, repository: ReconciliationRepository):
        self.repository = repository

    def review(self, command: Command | None = None) -> Review:
        data = self.repository.state()
        try:
            inputs = Inputs.model_validate(data["inputs"])
            history = TypeAdapter(list[History]).validate_python(data["history"])
            prior = TypeAdapter(dict[str, Command]).validate_python(data["decisions"])
            if command:
                for entry in history:
                    if entry.command.request_id == command.request_id:
                        if entry.actor != self.repository.db.user_id or entry.command != command:
                            raise HTTPException(409, "Request key already used.")
                        return self.review()
                if command.version != data["version"] or command.digest != data["digest"]:
                    raise HTTPException(409, "Review changed. Reload evidence.")
                if (data["stale"] or not history) != (command.action == "start"):
                    raise HTTPException(409, "Start a new version when evidence changes.")
            result = reconcile(inputs, prior, command)
            if command:
                self.repository.append(command, result)
                return self.review()
            return Review(
                version=data["version"],
                digest=data["digest"],
                stale=data["stale"],
                result=result,
                history=history,
            )
        except ReviewError as error:
            raise HTTPException(422, str(error)) from None
        except (ValueError, KeyError, TypeError, ArithmeticError):
            raise HTTPException(422, "Review the source data before reconciling.") from None
