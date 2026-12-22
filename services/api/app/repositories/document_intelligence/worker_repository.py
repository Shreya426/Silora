"""Each call is a short transaction with a dedicated database identity."""

import json
import logging
import time
from typing import Any
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.config import Settings
from app.schemas.document_intelligence.processing import BoundOriginal, Claim, Publication


class _InputRepository:
    role_statement: str

    def __init__(self, settings: Settings):
        if not settings.worker_database_url:
            raise ValueError("Set WORKER_DATABASE_URL for the dedicated processing login")
        self.dsn = settings.worker_database_url
        self.seconds = settings.worker_lease_seconds
        self.limit = settings.worker_max_attempts

    def _one(self, query: str, args: tuple[object, ...]) -> dict[str, Any] | None:
        start = time.monotonic()
        with psycopg.connect(
            self.dsn.get_secret_value(),
            connect_timeout=5,
            row_factory=dict_row,
            prepare_threshold=None,
        ) as connection:
            connected = time.monotonic()
            connection.execute(self.role_statement)
            connection.execute("set local statement_timeout='10s'")
            row = connection.execute(query, args).fetchone()
            logging.getLogger("silora.processing").info(
                json.dumps(
                    {
                        "event": "worker_database",
                        "connect_ms": round(1000 * (connected - start), 2),
                        "query_ms": round(1000 * (time.monotonic() - connected), 2),
                    }
                )
            )
            return row

    def bound_input(self, job_id: UUID, owner: UUID, attempt: int) -> BoundOriginal | None:
        row = self._one(
            "select * from silora_private.processing_input(%s,%s,%s)", (job_id, owner, attempt)
        )
        return BoundOriginal.model_validate(row) if row else None


class BrokerRepository(_InputRepository):
    """The broker login has no membership in the processing role."""

    role_statement = "set local role silora_storage_broker"


class WorkerRepository(_InputRepository):
    role_statement = "set local role silora_document_worker"

    def claim(self, owner: UUID) -> Claim | None:
        row = self._one(
            "select * from silora_private.take_processing_job(%s,%s,%s)",
            (owner, self.seconds, self.limit),
        )
        return Claim.model_validate(row) if row else None

    @staticmethod
    def identity(job: Claim) -> tuple[UUID, UUID, int]:
        return job.id, job.lease_owner, job.attempt_count

    def original(self, job: Claim) -> BoundOriginal | None:
        return self.bound_input(*self.identity(job))

    def renew(self, job: Claim) -> bool:
        row = self._one(
            "select silora_private.heartbeat_processing_job(%s,%s,%s,%s) as live",
            (*self.identity(job), self.seconds),
        )
        return bool(row and row["live"])

    def fail(self, job: Claim, code: str, delay: int | None) -> bool:
        row = self._one(
            "select silora_private.record_processing_error(%s,%s,%s,%s,%s) as saved",
            (*self.identity(job), code, delay),
        )
        return bool(row and row["saved"])

    def publish(self, job: Claim, output: Publication) -> UUID:
        result = output.result
        row = self._one(
            "select silora_private.publish_governed_job(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) as version_id",
            (
                *self.identity(job),
                output.status,
                result.schema_version,
                Jsonb(result.classification.model_dump(mode="json")),
                Jsonb([field.model_dump(mode="json") for field in output.fields]),
                result.missing_fields,
                Jsonb([issue.model_dump(mode="json") for issue in result.validation_errors]),
                output.page_methods,
                output.classification_method,
                Jsonb(output.governance),
            ),
        )
        if not row or not isinstance(row["version_id"], UUID):
            raise RuntimeError("Publication did not return a version")
        return row["version_id"]

    def take_projection(self) -> dict[str, Any] | None:
        row = self._one("select silora_private.take_projection() as source", ())
        return dict(row["source"]) if row and row["source"] else None

    def finish_projection(self, token: str, report: dict[str, Any]) -> bool:
        row = self._one(
            "select silora_private.finish_projection(%s,%s) as saved", (token, Jsonb(report))
        )
        return bool(row and row["saved"])
