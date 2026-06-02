"""Order repository helpers."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.storage.models import Order


async def get_order(db: AsyncSession, order_id: str) -> Order | None:
    """Fetch an order by order ID.

    Args:
        db: Async database session.
        order_id: Order ID.

    Returns:
        The matching order, or None when it does not exist.
    """
    result = await db.execute(select(Order).where(Order.order_id == order_id))
    return result.scalar_one_or_none()


async def cancel_order(db: AsyncSession, order_id: str) -> Order:
    """Cancel an order in `Preparing` status.

    Uses SELECT FOR UPDATE to avoid concurrent cancellation races.

    Args:
        db: Async database session.
        order_id: Order ID to cancel.

    Returns:
        The canceled order.

    Raises:
        ValueError: The order does not exist or is not cancelable.
    """
    async with db.begin():
        result = await db.execute(select(Order).where(Order.order_id == order_id).with_for_update())
        order = result.scalar_one_or_none()

        if order is None:
            raise ValueError(f"Unknown order ID: {order_id}")

        if order.status != "Preparing":
            raise ValueError(f"Order cannot be canceled in status: {order.status}")

        order.status = "Cancelled"
        order.updated_at = datetime.now(UTC)

    await db.refresh(order)
    return order
