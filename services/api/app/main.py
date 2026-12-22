import asyncio
import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api import (
    assistant,
    cases,
    dashboard,
    document_processing,
    documents,
    extraction_review,
    intelligence,
    investigations,
    reconciliation,
    workspaces,
)
from app.api.health import router
from app.api.identity import router as identity_router
from app.auth import SupabaseAuthorization
from app.config import Settings
from app.repositories.intelligence import AnalysisPublisher
from app.repositories.investigations import InvestigationWriter
from app.repositories.reconciliation import VersionWriter
from app.repositories.transport import BorrowedTransport
from app.services.access_audit import AccessAudit
from app.services.assistant_actions import Approvals
from app.services.investigations.provider import startup_guidance
from app.services.operations import Diagnostics
from app.services.request_limits import RequestLimits
from app.services.storage import DocumentStorageService


def create_app(settings: Settings) -> FastAPI:
    @asynccontextmanager
    async def lifespan(instance: FastAPI) -> AsyncIterator[None]:
        diagnostics: Diagnostics = instance.state.diagnostics
        task = await diagnostics.start()
        guidance = instance.state.synthetic_guidance
        if guidance and (
            not guidance.audit
            or any(
                outcome in {"failed", "timeout", "unsupported"} for _, outcome, _ in guidance.audit
            )
        ):
            diagnostics.provider_failure()
        with httpx.HTTPTransport(
            limits=httpx.Limits(max_connections=48, max_keepalive_connections=16), trust_env=False
        ) as pool:
            instance.state.auth.pool = BorrowedTransport(pool)
            for service in (
                instance.state.storage,
                instance.state.version_writer,
                instance.state.analysis_publisher,
                instance.state.investigation_writer,
            ):
                service.pool = instance.state.auth.pool
            try:
                yield
            finally:
                instance.state.auth.pool = None
                for service in (
                    instance.state.storage,
                    instance.state.version_writer,
                    instance.state.analysis_publisher,
                    instance.state.investigation_writer,
                ):
                    service.pool = None
                await diagnostics.stop(task)

    api = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
        openapi_url=None if settings.app_env == "production" else "/openapi.json",
    )
    api.state.approvals = Approvals()
    api.include_router(assistant.router, prefix=settings.api_v1_prefix)
    api.state.analysis_slots = asyncio.Semaphore(4)
    api.state.diagnostics = Diagnostics(settings)
    api.state.processing_formats = settings.processing_formats.split(",")
    api.state.auth = SupabaseAuthorization(settings)
    api.state.analysis_publisher = AnalysisPublisher(settings)
    api.include_router(intelligence.router, prefix=settings.api_v1_prefix)
    api.state.synthetic_guidance = startup_guidance(settings)
    api.state.investigation_writer = InvestigationWriter(settings)
    api.include_router(investigations.router, prefix=settings.api_v1_prefix)
    api.state.version_writer = VersionWriter(settings)
    api.include_router(reconciliation.router, prefix=settings.api_v1_prefix)
    api.state.storage = DocumentStorageService(settings)
    api.add_middleware(RequestLimits)
    api.add_middleware(AccessAudit)
    for module in (workspaces, cases, documents, dashboard, document_processing, extraction_review):
        api.include_router(module.router, prefix=settings.api_v1_prefix)
    api.include_router(identity_router, prefix=settings.api_v1_prefix)
    api.add_middleware(
        CORSMiddleware,
        allow_origins=settings.frontend_origin.split(","),
        expose_headers=["X-Request-ID", "X-Error-Code", "Retry-After"],
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Authorization", "Content-Type", "X-Purpose-ID"],
    )
    api.include_router(router)
    api.include_router(router, prefix=settings.api_v1_prefix)

    @api.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, exc: RequestValidationError) -> JSONResponse:
        request.state.failure = exc
        return JSONResponse(
            {"detail": "Check the submitted fields and try again."}, status_code=422
        )

    logger = logging.getLogger("silora")
    if not logger.handlers:
        logger.addHandler(logging.StreamHandler())
        logger.propagate = False
    logger.setLevel(logging.INFO)
    logger.info(json.dumps({"event": "api_configured", "environment": settings.app_env}))

    @api.exception_handler(StarletteHTTPException)
    async def expected_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        request.state.failure = exc
        messages = {
            400: "Check the submitted fields and try again.",
            401: "Your session expired. Log in again.",
            403: "Access denied.",
            404: "Record not found.",
            405: "Method not allowed.",
            409: "The record changed. Refresh before retrying.",
            413: "Check the file size.",
            422: "Check the submitted fields and try again.",
            429: "Too many requests. Try again in a minute.",
        }
        detail = messages.get(exc.status_code, "This operation is temporarily unavailable.")
        if exc.detail == "Check eligibility and remaining event amount.":
            detail = exc.detail
        if (
            exc.status_code == 409
            and exc.detail == "Processing or review state changed. Refresh and retry."
        ):
            detail = "Review state changed. Refresh and retry."
        headers = (
            {"WWW-Authenticate": "Bearer"}
            if exc.status_code == 401
            else {"Retry-After": "60"}
            if exc.status_code == 429
            else {}
        )
        return JSONResponse({"detail": detail}, status_code=exc.status_code, headers=headers)

    return api


app = create_app(Settings())
