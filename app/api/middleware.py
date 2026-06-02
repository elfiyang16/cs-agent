"""Request middleware helpers for token budget accounting."""

from __future__ import annotations

from datetime import UTC, datetime

from app.config import settings
from app.observability.logger import get_logger
from app.storage.redis_client import get_redis

logger = get_logger()

_KEY_PREFIX = "token_budget:"
_DAY_TTL = 86_400  # 24 hours


def _budget_key(user_id: str) -> str:
    """Return the Redis key for a user's daily token spend."""
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    return f"{_KEY_PREFIX}{user_id}:{today}"


async def is_within_budget(user_id: str) -> bool:
    """Check whether the user can spend more model tokens today."""
    if settings.token_budget_daily <= 0:
        return True

    redis = get_redis()
    key = _budget_key(user_id)
    current = await redis.get(key)
    used = int(current) if current else 0

    if used >= settings.token_budget_daily:
        logger.warning(
            "token_budget_exceeded",
            user_id=user_id,
            used=used,
            limit=settings.token_budget_daily,
        )
        return False
    return True


async def record_token_spend(user_id: str, tokens: int) -> None:
    """Record model token spend for the current day."""
    if settings.token_budget_daily <= 0 or tokens <= 0:
        return

    redis = get_redis()
    key = _budget_key(user_id)
    new_total = await redis.incrby(key, tokens)
    if new_total == tokens:
        await redis.expire(key, _DAY_TTL)
    logger.info("token_spend_recorded", user_id=user_id, added=tokens, total=new_total)
