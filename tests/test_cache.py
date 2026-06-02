"""Unit tests for the exact-match response cache."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.agent.cache import _cache_key, _normalize_query, get_cached_response, set_cached_response


def test_normalize_query_lowercases() -> None:
    assert _normalize_query("Shipping Lookup") == "shipping lookup"
    assert _normalize_query("HELLO WORLD") == "hello world"


def test_normalize_query_collapses_whitespace() -> None:
    assert _normalize_query("  hello   world  ") == "hello world"
    assert _normalize_query("a	b") == "a b"


def test_cache_key_same_for_normalized_equivalent() -> None:
    assert _cache_key("return policy", "user1") == _cache_key("RETURN policy  ", "user1")
    assert _cache_key("hello", "user1") == _cache_key("HELLO", "user1")


def test_cache_key_different_for_different_queries() -> None:
    assert _cache_key("shipping lookup", "user1") != _cache_key("return policy", "user1")


def test_cache_key_different_for_different_users() -> None:
    assert _cache_key("refund policy", "user1") != _cache_key("refund policy", "user2")


@pytest.mark.asyncio
async def test_get_cached_response_returns_none_on_miss() -> None:
    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value=None)
    with patch("app.agent.cache.get_redis", return_value=mock_redis):
        result = await get_cached_response("unknown question", user_id="user1")
    assert result is None


@pytest.mark.asyncio
async def test_get_cached_response_returns_cached_value() -> None:
    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value="cached response")
    with patch("app.agent.cache.get_redis", return_value=mock_redis):
        result = await get_cached_response("How do returns work?", user_id="user1")
    assert result == "cached response"


@pytest.mark.asyncio
async def test_get_cached_response_returns_none_on_redis_error() -> None:
    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(side_effect=ConnectionError("Redis connection failed"))
    with patch("app.agent.cache.get_redis", return_value=mock_redis):
        result = await get_cached_response("question", user_id="user1")
    assert result is None


@pytest.mark.asyncio
async def test_set_cached_response_calls_setex() -> None:
    mock_redis = AsyncMock()
    mock_redis.setex = AsyncMock()
    with patch("app.agent.cache.get_redis", return_value=mock_redis):
        await set_cached_response("question", "response", user_id="user1")
    mock_redis.setex.assert_awaited_once()
    args = mock_redis.setex.call_args[0]
    assert args[2] == "response"


@pytest.mark.asyncio
async def test_set_cached_response_does_not_raise_on_redis_error() -> None:
    mock_redis = AsyncMock()
    mock_redis.setex = AsyncMock(side_effect=ConnectionError("Redis connection failed"))
    with patch("app.agent.cache.get_redis", return_value=mock_redis):
        await set_cached_response("question", "response", user_id="user1")


@pytest.mark.asyncio
async def test_get_cached_response_disabled_when_ttl_zero() -> None:
    mock_redis = AsyncMock()
    with (
        patch("app.agent.cache.settings") as mock_settings,
        patch("app.agent.cache.get_redis", return_value=mock_redis),
    ):
        mock_settings.semantic_cache_ttl_seconds = 0
        result = await get_cached_response("question", user_id="user1")
    mock_redis.get.assert_not_called()
    assert result is None


@pytest.mark.asyncio
async def test_set_cached_response_skipped_when_ttl_zero() -> None:
    mock_redis = AsyncMock()
    with (
        patch("app.agent.cache.settings") as mock_settings,
        patch("app.agent.cache.get_redis", return_value=mock_redis),
    ):
        mock_settings.semantic_cache_ttl_seconds = 0
        await set_cached_response("question", "response", user_id="user1")
    mock_redis.setex.assert_not_called()
