from uuid import UUID

from fastapi import HTTPException
from pydantic import ValidationError

from app.repositories.postgrest import Postgrest
from app.schemas.governance import PrivacyPreview, Resolution, Standardization


class GovernanceRepository:
    def __init__(self, db: Postgrest, workspace_id: UUID):
        self.db = db
        self.workspace = workspace_id

    def scope(self, document: UUID, version: UUID | None) -> dict[str, str | None]:
        return {
            "p_workspace": str(self.workspace),
            "p_document": str(document),
            "p_extraction": str(version) if version else None,
        }

    def audit(self, document: UUID, version: UUID | None) -> None:
        result, _ = self.db.send(
            "POST", "rpc/audit_evidence_access", {}, self.scope(document, version)
        )
        if result is not True:
            raise HTTPException(503, "Evidence access could not be recorded.")

    def preview(self, document: UUID, version: UUID) -> PrivacyPreview:
        result, _ = self.db.send(
            "POST",
            "rpc/read_governance",
            {},
            {**self.scope(document, version), "p_restricted": False},
        )
        try:
            return PrivacyPreview.model_validate(result)
        except ValidationError:
            raise HTTPException(503, "Governance result unavailable.") from None

    def standardization(self, document: UUID, version: UUID) -> Standardization:
        result, _ = self.db.send(
            "POST",
            "rpc/read_governance",
            {},
            {**self.scope(document, version), "p_restricted": True},
        )
        try:
            return Standardization.model_validate(result)
        except ValidationError:
            raise HTTPException(503, "Governance result unavailable.") from None

    def resolve(self, document: UUID, version: UUID, decision: Resolution) -> int:
        result, _ = self.db.send(
            "POST",
            "rpc/resolve_entity_pair",
            {},
            {
                **self.scope(document, version),
                "p_left": str(decision.left_id),
                "p_right": str(decision.right_id),
                "p_expected": decision.expected_revision,
                "p_decision": decision.decision,
            },
        )
        return int(result)
