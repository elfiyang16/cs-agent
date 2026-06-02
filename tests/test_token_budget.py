"""Token budget middleware tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.api.middleware import is_within_budget, record_token_spend


@pytest.mark.asyncio
async def test_is_within_budget_unlimited_when_zero() -> None:
    with patch("app.api.middleware.settings") as mock_settings:
        mock_settings.token_budget_daily = 0
        result = await is_within_budget("user1")
    assert result is True


@pytest.mark.asyncio
async def test_is_within_budget_true_when_under_limit() -> None:
    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value="5000")
    with (
        patch("app.api.middleware.settings") as mock_settings,
        patch("app.api.middleware.get_redis", return_value=mock_redis),
    ):
        mock_settings.token_budget_daily = 100_000
        result = await is_within_budget("user1")
    assert result is True


@pytest.mark.asyncio
async def test_is_within_budget_false_when_at_limit() -> None:
    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value="100000")
    with (
        patch("app.api.middleware.settings") as mock_settings,
        patch("app.api.middleware.get_redis", return_value=mock_redis),
    ):
        mock_settings.token_budget_daily = 100_000
        result = await is_within_budget("user1")
    assert result is False


@pytest.mark.asyncio
async def test_is_within_budget_true_when_no_record() -> None:
    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value=None)
    with (
        patch("app.api.middleware.settings") as mock_settings,
        patch("app.api.middleware.get_redis", return_value=mock_redis),
    ):
        mock_settings.token_budget_daily = 100_000
        result = await is_within_budget("user1")
    assert result is True


@pytest.mark.asyncio
async def test_record_token_spend_skipped_when_unlimited() -> None:
    mock_redis = AsyncMock()
    with (
        patch("app.api.middleware.settings") as mock_settings,
        patch("app.api.middleware.get_redis", return_value=mock_redis),
    ):
        mock_settings.token_budget_daily = 0
        await record_token_spend("user1", 1000)
    mock_redis.incrby.assert_not_called()


@pytest.mark.asyncio
async def test_record_token_spend_increments_and_sets_expire_on_first_call() -> None:
    mock_redis = AsyncMock()
    mock_redis.incrby = AsyncMock(return_value=1000)  # First record equals the new token count
    mock_redis.expire = AsyncMock()
    with (
        patch("app.api.middleware.settings") as mock_settings,
        patch("app.api.middleware.get_redis", return_value=mock_redis),
    ):
        mock_settings.token_budget_daily = 100_000
        await record_token_spend("user1", 1000)
    mock_redis.incrby.assert_awaited_once()
    mock_redis.expire.assert_awaited_once()


@pytest.mark.asyncio
async def test_record_token_spend_no_expire_on_subsequent_calls() -> None:
    mock_redis = AsyncMock()
    mock_redis.incrby = AsyncMock(return_value=5000)  # Existing prior usage
    mock_redis.expire = AsyncMock()
    with (
        patch("app.api.middleware.settings") as mock_settings,
        patch("app.api.middleware.get_redis", return_value=mock_redis),
    ):
        mock_settings.token_budget_daily = 100_000
        await record_token_spend("user1", 500)
    mock_redis.expire.assert_not_called()


@pytest.mark.asyncio
async def test_record_token_spend_skipped_when_tokens_zero() -> None:
    mock_redis = AsyncMock()
    with (
        patch("app.api.middleware.settings") as mock_settings,
        patch("app.api.middleware.get_redis", return_value=mock_redis),
    ):
        mock_settings.token_budget_daily = 100_000
        await record_token_spend("user1", 0)
    mock_redis.incrby.assert_not_called()
