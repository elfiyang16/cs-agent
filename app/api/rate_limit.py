"""Shared SlowAPI rate limiter configuration."""

from __future__ import annotations

from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import settings


def _build_limiter() -> Limiter:
    """Create the app rate limiter."""
    limiter = Limiter(
        key_func=get_remote_address,
        storage_uri=settings.redis_url,
        strategy="fixed-window",
    )
    if not settings.rate_limit_enabled:
        limiter.enabled = False
    return limiter


limiter = _build_limiter()
