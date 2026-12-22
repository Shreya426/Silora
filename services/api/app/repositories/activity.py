from uuid import UUID

from app.repositories.cases import CaseRepository
from app.repositories.postgrest import MissingDatabaseFunction, Postgrest, Row
from app.schemas.case import CaseQuery


class ActivityRepository:
    def __init__(self, db: Postgrest, workspace_id: UUID):
        self.db = db
        self.workspace_id = workspace_id

    def overview(self) -> Row:
        target = {"target": str(self.workspace_id)}
        try:
            values: Row = self.db.send("POST", "rpc/dashboard_overview", values=target)[0]
        except MissingDatabaseFunction:
            # Older deployments still expose the original caller-scoped reads.
            metrics, _ = self.db.send("POST", "rpc/case_metrics", values=target)
            cases, _ = CaseRepository(self.db, self.workspace_id).list_cases(
                CaseQuery(page_size=5, sort="recent")
            )
            events, _ = self.events(None, 1, 6)
            return {"metrics": metrics, "recent_cases": cases, "activity": events}
        return values

    def events(self, case_id: UUID | None, page: int, page_size: int) -> tuple[list[Row], int]:
        params = {
            "workspace_id": f"eq.{self.workspace_id}",
            "order": "occurred_at.desc,id.desc",
            "limit": str(page_size),
            "offset": str((page - 1) * page_size),
        }
        if case_id:
            params["case_id"] = f"eq.{case_id}"
        events, total = self.db.send("GET", "timeline_events", params)
        return events, total
