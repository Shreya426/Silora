from uuid import UUID

from app.repositories.postgrest import Postgrest, Row


class DocumentRepository:
    def __init__(self, db: Postgrest, workspace_id: UUID):
        self.db = db
        self.scope = {"workspace_id": f"eq.{workspace_id}", "deleted_at": "is.null"}

    def list_documents(self, case_id: UUID | None, page: int, size: int) -> tuple[list[Row], int]:
        params = dict(
            self.scope,
            order="created_at.desc,id.desc",
            limit=str(size),
            offset=str((page - 1) * size),
        )
        if case_id:
            params["case_id"] = f"eq.{case_id}"
        rows, total = self.db.send("GET", "documents", params)
        return rows, total

    def find(self, document_id: UUID) -> Row:
        return self.db.one("GET", "documents", dict(self.scope, id=f"eq.{document_id}"))

    def duplicate(self, case_id: UUID, digest: str) -> bool:
        return bool(
            self.db.rows(
                "documents",
                dict(
                    self.scope,
                    case_id=f"eq.{case_id}",
                    sha256=f"eq.{digest}",
                    select="id",
                    limit="1",
                ),
            )
        )

    def attach(self, values: Row) -> Row:
        return self.db.one("POST", "documents", {}, values)
