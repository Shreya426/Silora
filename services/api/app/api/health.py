from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

router = APIRouter()


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "silora-api"


@router.get("/health")
async def health() -> Health:
    return Health()


@router.get("/ready")
async def ready(request: Request) -> Health:
    if (
        not request.app.state.auth.publishable_key
        or not await request.app.state.diagnostics.ready()
    ):
        raise HTTPException(503, "Unavailable")
    return Health()
