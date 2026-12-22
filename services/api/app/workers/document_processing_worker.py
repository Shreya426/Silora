"""Bounded worker lanes. PostgreSQL owns all state and retry transitions."""

import hashlib
import json
import logging
import signal
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from threading import Event, Thread
from uuid import UUID, uuid4

import psycopg
from fastapi import HTTPException
from pydantic import ValidationError

from app.config import Settings
from app.integrations.document_engines.contracts import ParsedDocument, ProcessingFailure
from app.integrations.document_engines.document_converter import DocumentConverter
from app.repositories.document_intelligence.worker_repository import WorkerRepository
from app.schemas.document_intelligence.processing import PIPELINE_VERSION, Claim, Publication
from app.services.governance.pipeline import GovernancePipeline
from app.services.storage import DocumentStorageService, object_path
from app.workers.storage_broker import LeaseStorage

logger = logging.getLogger("silora.processing")


def log_event(event: str, owner: UUID, job: Claim | None = None, **fields: object) -> None:
    data: dict[str, object] = {
        "event": event,
        "worker_id": hashlib.sha256(owner.bytes).hexdigest()[:16],
        **fields,
    }
    if job:
        data.update(
            job_id=str(job.id),
            document_id=str(job.document_id),
            attempt=job.attempt_count,
            retry_count=job.attempt_count - 1,
            lease_until_at_claim=job.lease_until.isoformat(),
        )
    logger.info(json.dumps(data))


class DocumentWorker:
    def __init__(
        self,
        settings: Settings,
        repository: WorkerRepository,
        storage: DocumentStorageService | LeaseStorage,
        converter: DocumentConverter,
        extract: Callable[[ParsedDocument], Publication],
        governance: GovernancePipeline | None = None,
    ):
        self.settings = settings
        self.repository = repository
        self.storage = storage
        self.converter = converter
        self.extract = extract
        self.governance = governance
        self.owner = uuid4()
        self.shutdown = Event()

    def _heartbeat(self, job: Claim, finished: Event, lost: Event) -> None:
        while not finished.wait(self.settings.worker_heartbeat_seconds):
            try:
                if not self.repository.renew(job):
                    lost.set()
                    return
                log_event(
                    "lease_renewed",
                    self.owner,
                    job,
                    lease_seconds=self.settings.worker_lease_seconds,
                )
            except psycopg.Error:
                lost.set()
                log_event("heartbeat_failed", self.owner, job)
                return

    def _process(self, job: Claim, lost: Event) -> Publication:
        if job.pipeline_version != PIPELINE_VERSION:
            raise ProcessingFailure("unsupported_pipeline")
        original = self.repository.original(job)
        if not original:
            raise ProcessingFailure("ineligible")
        key = object_path(
            job.workspace_id,
            job.case_id,
            job.document_id,
            original.uploaded_by,
            job.source_sha256,
            original.size_bytes,
            original.media_type,
            original.original_name,
        )
        if (
            original.workspace_id,
            original.case_id,
            original.id,
            original.sha256,
            original.object_key,
        ) != (job.workspace_id, job.case_id, job.document_id, job.source_sha256, key):
            raise ProcessingFailure("binding_mismatch")
        if original.size_bytes > self.settings.processing_max_bytes:
            raise ProcessingFailure("resource_limit")
        try:
            log_event("original_requested", self.owner, job, workspace_id=str(job.workspace_id))
            content = (
                self.storage.retrieve(job)
                if isinstance(self.storage, LeaseStorage)
                else self.storage.download(key, job.source_sha256)
            )
            log_event("original_received", self.owner, job, workspace_id=str(job.workspace_id))
        except HTTPException as exc:
            log_event(
                "original_denied_or_failed", self.owner, job, workspace_id=str(job.workspace_id)
            )
            if exc.status_code == 502:
                raise ProcessingFailure("integrity_failure") from exc
            raise ProcessingFailure("storage_unavailable", retry=True) from exc
        if len(content) != original.size_bytes:
            raise ProcessingFailure("integrity_failure")
        started = time.monotonic()
        parsed = self.converter.convert(original.original_name, original.media_type, content, lost)
        converted = time.monotonic()
        output = self.extract(parsed)
        log_event(
            "processed",
            self.owner,
            job,
            conversion_ms=round((converted - started) * 1000),
            extraction_ms=round((time.monotonic() - converted) * 1000, 2),
        )
        if self.governance:
            try:
                output.governance = self.governance.derive(parsed, output)
            except Exception:  # noqa: BLE001 - a failed derivative must never disclose the input
                output.governance = {"status": "failed"}
                log_event("governance_failed", self.owner, job)
        return output

    def run_once(self) -> bool:
        if self.shutdown.is_set():
            return False
        job = self.repository.claim(self.owner)
        if job is None:
            return False
        started = time.monotonic()
        finished, lost = Event(), Event()
        pulse = Thread(target=self._heartbeat, args=(job, finished, lost), daemon=True)
        pulse.start()
        log_event("claimed", self.owner, job)
        try:
            try:
                result = self._process(job, lost)
                if lost.is_set():
                    raise ProcessingFailure("lease_lost")
                self.repository.publish(job, result)
                log_event(
                    "published", self.owner, job, status=result.status, fields=len(result.fields)
                )
                return True
            except ProcessingFailure as exc:
                failure = exc
            except (psycopg.OperationalError, OSError):
                failure = ProcessingFailure("dependency_unavailable", retry=True)
            except (ValidationError, psycopg.IntegrityError, psycopg.DataError):
                failure = ProcessingFailure("invalid_extraction")
            except psycopg.errors.InsufficientPrivilege:
                failure = ProcessingFailure("ineligible")
            except Exception:  # noqa: BLE001 - isolate a failed job without exposing document text
                failure = ProcessingFailure("processing_error")
            if lost.is_set():
                log_event("lease_lost", self.owner, job)
                return True
            delay = (
                min(300, 2**job.attempt_count)
                if failure.retry
                and job.attempt_count < min(job.max_attempts, self.settings.worker_max_attempts)
                else None
            )
            saved = self.repository.fail(job, failure.code, delay)
            log_event(
                "processing_failed" if saved else "lease_lost",
                self.owner,
                job,
                category=failure.code,
                retry_in=delay,
            )
            return True
        finally:
            finished.set()
            pulse.join()
            log_event(
                "attempt_finished",
                self.owner,
                job,
                duration_ms=round((time.monotonic() - started) * 1000),
            )

    def _lane(self) -> None:
        while not self.shutdown.is_set():
            try:
                if self.governance and (source := self.repository.take_projection()):
                    try:
                        report = self.governance.regenerate(source)
                    except Exception:  # noqa: BLE001 - record a safe failure for any provider error
                        report = {"status": "failed"}
                    self.repository.finish_projection(source["token"], report)
                if self.run_once():
                    continue
            except (psycopg.Error, ValidationError):
                log_event("database_unavailable", self.owner)
            self.shutdown.wait(self.settings.worker_poll_seconds)

    def run(self) -> None:
        def stop(*_: object) -> None:
            self.shutdown.set()

        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, stop)
        log_event("ready", self.owner, concurrency=self.settings.processing_concurrency)
        with ThreadPoolExecutor(max_workers=self.settings.processing_concurrency) as executor:
            lanes = [
                executor.submit(self._lane) for _ in range(self.settings.processing_concurrency)
            ]
            for lane in lanes:
                lane.result()
        log_event("stopped", self.owner)
