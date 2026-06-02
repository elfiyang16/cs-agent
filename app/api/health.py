"""Liveness and dependency health endpoints."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Response, status
from sqlalchemy import text

from app.observability.logger import get_logger
from app.storage import redis_client
from app.storage.database import engine

logger = get_logger()

router = APIRouter()


@router.get("/")
def root() -> dict[str, str]:
    """Return a simple liveness response."""
    return {"status": "Server is running", "version": "2.0.0"}


@router.get("/health")
async def health(response: Response) -> dict[str, object]:
    """Check PostgreSQL and Redis availability."""
    postgres_status: Literal["ok", "unavailable"] = "ok"
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception:
        postgres_status = "unavailable"
        logger.exception("postgres_health_check_failed")

    redis_status: Literal["ok", "unavailable"] = "ok"
    try:
        if not await redis_client.ping():
            redis_status = "unavailable"
    except Exception:
        redis_status = "unavailable"
        logger.exception("redis_health_check_failed")

    overall = "ok" if postgres_status == "ok" and redis_status == "ok" else "degraded"
    if overall != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {
        "status": overall,
        "dependencies": {
            "postgres": postgres_status,
            "redis": redis_status,
        },
    }
