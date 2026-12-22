import time
from datetime import UTC, datetime
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.config import Settings
from app.integrations.document_engines.contracts import ProcessingFailure
from app.schemas.document_intelligence.processing import PIPELINE_VERSION, BoundOriginal, Claim
from app.services.storage import object_path
from app.workers.document_processing_worker import DocumentWorker


def worker_fixture() -> tuple[DocumentWorker, Mock, Claim]:
    settings = Settings(worker_heartbeat_seconds=1, worker_lease_seconds=6)
    repository = Mock()
    worker = DocumentWorker(settings, repository, Mock(), Mock(), Mock())
    job = Claim(
        id=uuid4(),
        case_id=uuid4(),
        workspace_id=uuid4(),
        document_id=uuid4(),
        pipeline_version=PIPELINE_VERSION,
        source_sha256="a" * 64,
        lease_owner=worker.owner,
        lease_until=datetime.now(UTC),
        attempt_count=1,
        max_attempts=3,
    )
    repository.claim.return_value = job
    actor = uuid4()
    key = object_path(
        job.workspace_id,
        job.case_id,
        job.document_id,
        actor,
        job.source_sha256,
        3,
        "application/pdf",
        "file.pdf",
    )
    repository.original.return_value = BoundOriginal(
        id=job.document_id,
        workspace_id=job.workspace_id,
        case_id=job.case_id,
        sha256=job.source_sha256,
        original_name="file.pdf",
        object_key=key,
        uploaded_by=actor,
        size_bytes=3,
        media_type="application/pdf",
    )
    worker.storage.download.return_value = b"pdf"
    return worker, repository, job


@pytest.mark.parametrize(
    ("recoverable", "attempt", "delay"), [(True, 1, 2), (True, 3, None), (False, 1, None)]
)
def test_failure_policy(recoverable: bool, attempt: int, delay: int | None) -> None:
    worker, repository, job = worker_fixture()
    job.attempt_count = attempt
    worker.converter.convert.side_effect = ProcessingFailure("test_failure", retry=recoverable)
    assert worker.run_once()
    repository.fail.assert_called_once_with(job, "test_failure", delay)
    repository.publish.assert_not_called()


def test_binding_prevents_privileged_download() -> None:
    worker, repository, job = worker_fixture()
    repository.original.return_value.object_key = "unrelated"
    worker.run_once()
    worker.storage.download.assert_not_called()
    repository.fail.assert_called_once_with(job, "binding_mismatch", None)


def test_cancellation_during_conversion() -> None:
    worker, repository, _ = worker_fixture()
    repository.renew.return_value = False

    def wait_for_cancel(name, mime, content, cancel):
        assert cancel.wait(3)
        raise ProcessingFailure("cancelled")

    worker.converter.convert.side_effect = wait_for_cancel
    worker.run_once()
    repository.renew.assert_called_once()
    repository.publish.assert_not_called()
    repository.fail.assert_not_called()


def test_shutdown_drains_current_job_and_stops_claiming() -> None:
    worker, repository, _ = worker_fixture()

    def stop_after_claim(*args):
        worker.shutdown.set()
        time.sleep(1.2)

    worker.converter.convert.side_effect = stop_after_claim
    worker.extract.return_value.status = "completed"
    worker.extract.return_value.fields = []
    assert worker.run_once()
    assert not worker.run_once()
    repository.claim.assert_called_once()
    repository.renew.assert_called_once()
    repository.publish.assert_called_once()


def test_worker_configuration() -> None:
    with pytest.raises(ValueError, match="Heartbeat"):
        Settings(worker_lease_seconds=10, worker_heartbeat_seconds=6)


def test_authentication_and_role_guards(monkeypatch: pytest.MonkeyPatch) -> None:
    from fastapi.testclient import TestClient

    from app.auth import Identity, Membership, current_user
    from app.main import create_app

    app = create_app(Settings())
    workspace, actor = uuid4(), uuid4()
    url = f"/api/v1/workspaces/{workspace}/documents/{uuid4()}/process"
    body = {"request_key": str(uuid4())}
    with TestClient(app) as client:
        assert client.post(url, json=body).status_code == 401
        app.dependency_overrides[current_user] = lambda: Identity.model_validate(
            {"user_id": actor, "token": "fixture"}
        )
        monkeypatch.setattr(
            app.state.auth,
            "get_active_membership",
            lambda *_: Membership(
                workspace_id=workspace, user_id=actor, role="reviewer", active=True
            ),
        )
        assert client.post(url, json=body).status_code == 403


def test_worker_does_not_log_secret_or_publish_after_storage_failure(caplog):
    import logging

    from fastapi import HTTPException

    worker, repo, job = worker_fixture()
    worker.storage.download.side_effect = HTTPException(503, "synthetic-private-token")
    with caplog.at_level(logging.INFO, logger="silora.processing"):
        worker.run_once()
    repo.fail.assert_called_once_with(job, "storage_unavailable", 2)
    repo.publish.assert_not_called()
    assert "synthetic-private-token" not in caplog.text and str(job.lease_owner) not in caplog.text


def test_failed_publication_retries_without_success():
    import psycopg

    worker, repo, job = worker_fixture()
    repo.publish.side_effect = psycopg.OperationalError("synthetic disconnect")
    worker.run_once()
    repo.fail.assert_called_once_with(job, "dependency_unavailable", 2)


def test_production_requires_isolated_worker(tmp_path, monkeypatch):
    import sys

    from app.integrations.document_engines.document_converter import converter_command
    from app.workers.run_processing import build_worker

    settings = Settings(
        app_env="production",
        supabase_url="https://fixture.invalid",
        supabase_publishable_key="sb_publishable_test",
    )
    with pytest.raises(ValueError, match="socket"):
        build_worker(settings)
    monkeypatch.setattr(sys, "platform", "win32")
    with pytest.raises(ProcessingFailure, match="isolation_unavailable"):
        converter_command(settings, tmp_path / "python", tmp_path)


def test_member_cannot_correct(monkeypatch):
    from fastapi.testclient import TestClient

    from app.auth import Identity, Membership, current_user
    from app.main import create_app

    app = create_app(Settings())
    actor, workspace = uuid4(), uuid4()
    url = f"/api/v1/workspaces/{workspace}/documents/{uuid4()}/reviews"
    with TestClient(app) as client:
        body = {"action": "confirmed", "expected_revision": 0, "extraction_id": str(uuid4())}
        assert client.post(url, json=body).status_code == 401
        app.dependency_overrides[current_user] = lambda: Identity.model_validate(
            {"user_id": actor, "token": "synthetic"}
        )
        monkeypatch.setattr(
            app.state.auth,
            "get_active_membership",
            lambda *_: Membership(
                workspace_id=workspace, user_id=actor, role="member", active=True
            ),
        )
        assert client.post(url, json=body).status_code == 403


def test_broker_accepts_only_live_bound_original(monkeypatch):
    from fastapi.testclient import TestClient

    from app.workers import storage_broker

    _, repo, job = worker_fixture()
    storage = Mock()
    storage.download.return_value = b"pdf"
    monkeypatch.setattr(storage_broker, "BrokerRepository", lambda _: repo)
    monkeypatch.setattr(storage_broker, "DocumentStorageService", lambda _: storage)
    body = {"job_id": str(job.id), "owner": str(job.lease_owner), "attempt": 1}
    with TestClient(storage_broker.create_broker()) as client:
        repo.bound_input.return_value = None
        assert client.post("/original", json=body).status_code == 403
        repo.bound_input.return_value = repo.original.return_value
        assert client.post("/original", json={**body, "path": "../other"}).status_code == 422
        assert client.post("/original", json=body).content == b"pdf"
        repo.original.return_value.object_key = "../other"
        assert client.post("/original", json=body).status_code == 403
        storage.download.assert_called_once()


def test_derivative_failure_preserves_machine_result(caplog):
    import logging

    worker, repo, _ = worker_fixture()
    worker.governance = Mock()
    worker.governance.derive.side_effect = RuntimeError("synthetic confidential value")
    output = worker.extract.return_value
    output.status = "completed"
    output.fields = []
    with caplog.at_level(logging.INFO, logger="silora.processing"):
        assert worker.run_once()
    assert output.governance == {"status": "failed"}
    repo.publish.assert_called_once()
    assert "synthetic confidential value" not in caplog.text


def test_denied_governance_access(monkeypatch):
    from fastapi.testclient import TestClient

    from app.auth import Identity, Membership, current_user
    from app.main import create_app

    app = create_app(Settings())
    workspace, actor = uuid4(), uuid4()
    path = f"/api/v1/workspaces/{workspace}/documents/{uuid4()}/extractions/{uuid4()}"
    with TestClient(app) as client:
        assert client.get(path + "/privacy").status_code == 401
        app.dependency_overrides[current_user] = lambda: Identity.model_validate(
            {"user_id": actor, "token": "synthetic"}
        )
        monkeypatch.setattr(
            app.state.auth,
            "get_active_membership",
            lambda *_: Membership(
                workspace_id=workspace, user_id=actor, role="member", active=True
            ),
        )
        for suffix in ("/privacy", "/standardization"):
            assert client.get(path + suffix).status_code == 403
