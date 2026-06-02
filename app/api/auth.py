"""JWT helpers and development-token endpoint."""

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.api.rate_limit import limiter
from app.config import settings

_JWT_ALGORITHM = "HS256"

router = APIRouter()


class DevTokenRequest(BaseModel):
    """Request body for issuing a local development token."""

    user_id: str = Field(..., min_length=1, max_length=100)


class DevTokenResponse(BaseModel):
    """Token response returned by the development endpoint."""

    access_token: str
    expires_in: int


def issue_token(user_id: str) -> tuple[str, int]:
    """Issue a signed JWT for a user ID."""
    expire_seconds = settings.jwt_expire_minutes * 60
    now = datetime.now(UTC)
    payload = {
        "sub": user_id,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=expire_seconds)).timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=_JWT_ALGORITHM)
    return token, expire_seconds


def verify_token(token: str) -> str:
    """Verify a JWT and return its subject user ID."""
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[_JWT_ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
    except jwt.PyJWTError as exc:
        raise ValueError(f"Invalid JWT: {exc}") from exc

    user_id = payload.get("sub")
    if not isinstance(user_id, str) or not user_id:
        raise ValueError("Invalid or unsupported value")
    return user_id


@router.post("/api/auth/dev-token", response_model=DevTokenResponse)
@limiter.limit(settings.rate_limit_dev_token)
def issue_dev_token(request: Request, body: DevTokenRequest) -> DevTokenResponse:
    """Issue a test token when debug mode is enabled."""
    if not settings.debug:
        raise HTTPException(status_code=404, detail="Not Found")

    token, expires_in = issue_token(body.user_id)
    return DevTokenResponse(access_token=token, expires_in=expires_in)
