"""Repository functions for chat logs."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.storage.models import ChatLog


async def create_chat_log(
    db: AsyncSession,
    *,
    log_id: str,
    user_id: str,
    question: str,
    answer: str,
    latency_ms: int | None = None,
    token_usage: dict[str, Any] | None = None,
) -> ChatLog:
    """Persist a chat log row."""
    log = ChatLog(
        id=uuid.UUID(log_id),
        user_id=user_id,
        question=question,
        answer=answer,
        latency_ms=latency_ms,
        token_usage=token_usage,
    )
    db.add(log)
    await db.commit()
    await db.refresh(log)
    return log


async def list_chat_logs(db: AsyncSession, *, limit: int = 100) -> list[ChatLog]:
    """Return recent chat logs, newest first."""
    result = await db.execute(select(ChatLog).order_by(ChatLog.created_at.desc()).limit(limit))
    return list(result.scalars().all())


async def update_feedback(db: AsyncSession, *, log_id: str, feedback: str) -> ChatLog | None:
    """Set feedback on a chat log if it exists."""
    try:
        target_id = uuid.UUID(log_id)
    except ValueError:
        return None

    await db.execute(update(ChatLog).where(ChatLog.id == target_id).values(feedback=feedback))
    await db.commit()

    result = await db.execute(select(ChatLog).where(ChatLog.id == target_id))
    return result.scalar_one_or_none()
