from uuid import UUID

from app.repositories.postgrest import Postgrest, Row


class WorkspaceRepository:
    def __init__(self, db: Postgrest):
        self.db = db

    def available(self) -> list[Row]:
        memberships = self.db.rows(
            "workspace_memberships",
            {
                "user_id": f"eq.{self.db.user_id}",
                "active": "eq.true",
                "select": "role,workspaces!inner(*,cases(id))",
                "workspaces.cases.limit": "1",
                "order": "created_at.asc,id.asc",
            },
        )
        return [
            dict(m["workspaces"], role=m["role"], has_cases=bool(m["workspaces"].get("cases")))
            for m in memberships
        ]

    def create(self, details: Row) -> UUID:
        result = self.db.send("POST", "rpc/open_workspace", values={"details": details})[0]
        return UUID(result)

    def details(self, workspace_id: UUID, changes: Row | None = None) -> Row:
        return self.db.one(
            "PATCH" if changes else "GET", "workspaces", {"id": f"eq.{workspace_id}"}, changes
        )

    def members(self, workspace_id: UUID) -> list[Row]:
        members: list[Row] = self.db.send(
            "POST", "rpc/workspace_roster", values={"target": str(workspace_id)}
        )[0]
        return members

    def update_member(self, workspace_id: UUID, user_id: UUID, changes: Row) -> Row:
        return self.db.one(
            "PATCH",
            "workspace_memberships",
            {"workspace_id": f"eq.{workspace_id}", "user_id": f"eq.{user_id}"},
            changes,
        )
