from uuid import UUID

from pydantic import BaseModel

from app.repositories.activity import ActivityRepository
from app.repositories.cases import CaseRepository
from app.schemas.case import CaseRecord
from app.schemas.evidence import Activity, ActivityPage, Metrics


class Dashboard(BaseModel):
    metrics: Metrics
    recent_cases: list[CaseRecord]
    activity: list[Activity]


class DashboardService:
    def __init__(self, activity: ActivityRepository, cases: CaseRepository):
        self.activity = activity
        self.cases = cases

    def timeline(self, case_id: UUID | None, page: int, size: int) -> ActivityPage:
        if case_id:
            self.cases.find(case_id)
        events, total = self.activity.events(case_id, page, size)
        return ActivityPage(
            items=[Activity.model_validate(event) for event in events],
            page=page,
            total=total,
            page_size=size,
        )

    def overview(self) -> Dashboard:
        return Dashboard.model_validate(self.activity.overview())
