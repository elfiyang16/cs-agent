"""Customer support agent tools for orders, refunds, and handoff."""

from __future__ import annotations

from datetime import datetime

from langchain.tools import tool

from app.observability.logger import get_logger
from app.storage.database import AsyncSessionLocal
from app.storage.repositories import order_repo

logger = get_logger()


@tool
async def search_order_status(order_id: str) -> str:
    """Look up an order by order ID.

    Returns status, item, price, purchase date, and days elapsed. The agent
    must call this before cancellation or refund calculation.
    """
    logger.info("order lookup tool called", order_id=order_id)
    async with AsyncSessionLocal() as db:
        order = await order_repo.get_order(db, order_id)

    if order is None:
        return "No order was found. Please check the order ID and try again."

    days_passed = (datetime.now().date() - order.purchased_at).days
    return (
        f"Order ID: {order_id}\n"
        f"- Status: {order.status}\n"
        f"- Item: {order.item}\n"
        f"- Price: ${order.price}\n"
        f"- Purchase date: {order.purchased_at} ({days_passed} days elapsed)"
    )


@tool
async def cancel_order(order_id: str) -> str:
    """Cancel an order by order ID. Only `Preparing` orders can be canceled."""
    logger.info("order cancellation tool called", order_id=order_id)
    async with AsyncSessionLocal() as db:
        try:
            await order_repo.cancel_order(db, order_id)
        except ValueError as e:
            return str(e)

    return f"Order {order_id} has been canceled."


@tool
def refund_calculator(price: int, days_passed: int) -> str:
    """Calculate a refund amount from price and elapsed days.

    The agent must call `search_order_status` first to obtain exact values.
    """
    logger.info("refund calculator tool called", price=price, days_passed=days_passed)
    if days_passed <= 7:
        return f"A full refund is available. Estimated refund: ${price}."
    elif days_passed <= 14:
        refund_amount = int(price * 0.9)
        return f"A 90% refund is available. Estimated refund: ${refund_amount}."
    else:
        return "Refund is not available because more than 14 days have passed since purchase."


@tool
def transfer_to_human(reason: str) -> str:
    """Use when the user wants a human or the AI cannot resolve the issue.

    The reason should summarize why handoff is needed.
    """
    logger.info("human handoff requested", reason=reason)
    return (
        "A human handoff request has been received. "
        "A support agent will join the chat shortly."
    )
