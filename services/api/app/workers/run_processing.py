"""Explicit process entry point. Never started by API imports."""

import logging

from app.config import Settings
from app.integrations.document_engines.document_converter import DocumentConverter
from app.repositories.document_intelligence.worker_repository import WorkerRepository
from app.services.document_intelligence.extraction import extract_document
from app.services.governance.pipeline import GovernancePipeline
from app.services.governance.policy import GovernancePolicy
from app.services.storage import DocumentStorageService

from .document_processing_worker import DocumentWorker
from .storage_broker import LeaseStorage


def build_worker(settings: Settings) -> DocumentWorker:
    storage: LeaseStorage | DocumentStorageService
    if settings.worker_storage_socket:
        if settings.supabase_secret_key or settings.groq_api_key:
            raise ValueError("Do not inject Storage or AI secrets into the worker")
        storage = LeaseStorage(settings.worker_storage_socket)
    elif settings.app_env in ("production", "staging"):
        raise ValueError("A private worker storage socket is required")
    elif not settings.supabase_url or not settings.supabase_secret_key:
        raise ValueError("Configure private Storage for the worker")
    else:
        storage = DocumentStorageService(settings)
    return DocumentWorker(
        settings,
        WorkerRepository(settings),
        storage,
        DocumentConverter(settings),
        extract_document,
        GovernancePipeline(GovernancePolicy(mode=settings.governance_redaction_mode)),
    )


def main() -> None:
    logger = logging.getLogger("silora.processing")
    logger.setLevel(logging.INFO)
    logger.addHandler(logging.StreamHandler())
    logger.propagate = False
    build_worker(Settings()).run()


if __name__ == "__main__":
    main()
