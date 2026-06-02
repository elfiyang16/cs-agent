"""Prometheus metrics endpoint."""

from __future__ import annotations

import hmac

from fastapi import APIRouter, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.config import settings

router = APIRouter()

_BEARER_PREFIX = "Bearer "


@router.get("/metrics")
def metrics(request: Request) -> Response:
    """Return Prometheus metrics, optionally protected by a bearer token."""
    expected = settings.metrics_bearer_token
    if expected:
        auth = request.headers.get("Authorization", "")
        if not auth.startswith(_BEARER_PREFIX) or not hmac.compare_digest(
            auth[len(_BEARER_PREFIX) :], expected
        ):
            raise HTTPException(status_code=401, detail="Unauthorized")

    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
