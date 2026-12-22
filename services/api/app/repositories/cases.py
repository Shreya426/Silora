import re
from uuid import UUID

from app.repositories.postgrest import Postgrest, Row
from app.schemas.case import CaseQuery


class CaseRepository:
    def __init__(self, db: Postgrest, workspace_id: UUID):
        self.db = db
        self.scope = {"workspace_id": f"eq.{workspace_id}"}

    def list_cases(self, query: CaseQuery) -> tuple[list[Row], int]:
        order = {
            "recent": "updated_at.desc",
            "oldest": "updated_at.asc",
            "amount": "disputed_amount.desc.nullslast",
            "title": "title.asc",
        }[query.sort]
        params = dict(
            self.scope,
            order=order + ",id.asc",
            limit=str(query.page_size),
            offset=str((query.page - 1) * query.page_size),
        )
        if query.status:
            params["status"] = "eq." + query.status
        if query.priority:
            params["priority"] = "eq." + query.priority
        if query.search.strip():
            term = re.sub(r"[^\w /-]", " ", query.search.strip()).strip().replace("_", " ")
            if not term:
                return [], 0
            params["or"] = (
                "("
                + ",".join(
                    f"{field}.ilike.*{term}*"
                    for field in ("reference", "title", "buyer_name", "invoice_reference")
                )
                + ")"
            )
        rows, count = self.db.send("GET", "cases", params)
        return rows, count

    def find(self, case_id: UUID) -> Row:
        return self.db.one("GET", "cases", dict(self.scope, id=f"eq.{case_id}"))

    def create(self, values: Row) -> Row:
        return self.db.one("POST", "cases", {}, values)

    def update(self, case_id: UUID, version: str, values: Row) -> Row:
        return self.db.one(
            "PATCH",
            "cases",
            dict(self.scope, id=f"eq.{case_id}", updated_at="eq." + version),
            values,
        )
