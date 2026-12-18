import json
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.health import router
from app.config import Settings


def create_app(settings: Settings) -> FastAPI:
    api = FastAPI(title=settings.app_name, version="0.1.0")
    api.add_middleware(
        CORSMiddleware, allow_origins=settings.frontend_origin.split(","), allow_methods=["GET"]
    )
    api.include_router(router)
    api.include_router(router, prefix=settings.api_v1_prefix)
    logger = logging.getLogger("silora")
    if not logger.handlers:
        logger.addHandler(logging.StreamHandler())
        logger.propagate = False
    logger.setLevel(logging.INFO)
    logger.info(json.dumps({"event": "api_configured", "environment": settings.app_env}))

    @api.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.error(json.dumps({"event": "request_failed", "status": 500}))
        return JSONResponse({"detail": "Internal server error"}, status_code=500)

    return api


app = create_app(Settings())
