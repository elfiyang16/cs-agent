"""Redis connection lifecycle helpers."""

from __future__ import annotations

import redis.asyncio as aioredis  # type: ignore[import]

from app.config import settings

_redis: aioredis.Redis | None = None


def get_redis() -> aioredis.Redis:
    """Return the initialized Redis client."""
    if _redis is None:
        raise RuntimeError("Redis client has not been initialized")
    return _redis


async def initialize_redis() -> None:
    """Create and validate the shared Redis client."""
    global _redis
    _redis = aioredis.from_url(settings.redis_url, decode_responses=True)
    await _redis.ping()


async def close_redis() -> None:
    """Close the shared Redis client."""
    global _redis
    if _redis is not None:
        await _redis.aclose()
        _redis = None


async def ping() -> bool:
    """Return whether Redis responds to ping."""
    try:
        client = get_redis()
        return await client.ping()
    except Exception:
        return False
