"""Unit tests for agent tools."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, patch

import pytest

from app.agent.tools import refund_calculator, search_order_status


def test_refund_calculator_full_refund() -> None:
    """Full refund is available within 7 days."""
    result = refund_calculator.invoke({"price": 10000, "days_passed": 3})
    assert "full refund" in result.lower()
    assert "$10000" in result


def test_refund_calculator_partial_refund() -> None:
    """90 percent refund is available within 14 days."""
    result = refund_calculator.invoke({"price": 10000, "days_passed": 10})
    assert "90%" in result
    assert "$9000" in result


def test_refund_calculator_expired() -> None:
    """Refund is unavailable after the policy window expires."""
    result = refund_calculator.invoke({"price": 10000, "days_passed": 15})
    assert "not available" in result.lower()


@pytest.mark.asyncio
@patch("app.agent.tools.order_repo.get_order")
async def test_search_order_exists(mock_get: AsyncMock) -> None:
    """Existing orders return order details."""
    from app.storage.models import Order

    mock_order = Order(
        order_id="A101",
        status="Delivered",
        item="Wireless Keyboard",
        price=50000,
        purchased_at=date(2025, 1, 1),
    )
    mock_get.return_value = mock_order

    result = await search_order_status.ainvoke({"order_id": "A101"})
    assert "Order ID: A101" in result
    assert "Delivered" in result


@pytest.mark.asyncio
@patch("app.agent.tools.order_repo.get_order", new_callable=AsyncMock, return_value=None)
async def test_search_order_not_found(mock_get: AsyncMock) -> None:
    """Missing orders return a helpful not-found message."""
    result = await search_order_status.ainvoke({"order_id": "Z999"})
    assert "No order was found" in result
