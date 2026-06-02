"""Redis-backed semantic response cache."""

from __future__ import annotations

import hashlib
import re

from app.config import settings
from app.observability.logger import get_logger
from app.storage.redis_client import get_redis

logger = get_logger()

_CACHE_KEY_PREFIX = "semantic_cache:"


def _normalize_query(query: str) -> str:
    """Normalize a query before hashing it for cache lookup."""
    return re.sub(r"\s+", " ", query.lower().strip())


def _cache_key(query: str, user_id: str) -> str:
    """Build a stable per-user cache key for a query."""
    normalized = _normalize_query(query)
    digest = hashlib.sha256(f"{user_id}:{normalized}".encode()).hexdigest()[:16]
    return f"{_CACHE_KEY_PREFIX}{digest}"


async def get_cached_response(query: str, user_id: str) -> str | None:
    """Return a cached response if semantic caching is enabled and populated."""
    if settings.semantic_cache_ttl_seconds <= 0:
        return None
    try:
        redis = get_redis()
        key = _cache_key(query, user_id)
        cached = await redis.get(key)
        if cached:
            logger.info("semantic_cache_hit", key=key, user_id=user_id)
        return cached
    except Exception:
        logger.warning("semantic_cache_read_failed", exc_info=True)
        return None


async def set_cached_response(query: str, response: str, user_id: str) -> None:
    """Store a response in the semantic cache."""
    if settings.semantic_cache_ttl_seconds <= 0:
        return
    try:
        redis = get_redis()
        key = _cache_key(query, user_id)
        await redis.setex(key, settings.semantic_cache_ttl_seconds, response)
        logger.info("semantic_cache_stored", key=key, ttl=settings.semantic_cache_ttl_seconds)
    except Exception:
        logger.warning("semantic_cache_write_failed", exc_info=True)
