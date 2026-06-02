"""Chat log and feedback endpoints."""

from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.rate_limit import limiter
from app.config import settings
from app.observability.logger import get_logger
from app.storage.database import get_db
from app.storage.repositories import chat_log_repo

logger = get_logger()

router = APIRouter()


class FeedbackRequest(BaseModel):
    """Request body for rating an answer."""

    feedback: Literal["up", "down"] = Field(..., description="Feedback type: 'up' or 'down'")


@router.put("/api/logs/{log_id}/feedback")
@limiter.limit(settings.rate_limit_logs_feedback)
async def update_feedback(
    request: Request,
    log_id: str,
    body: FeedbackRequest,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Attach user feedback to a chat log."""
    log = await chat_log_repo.update_feedback(db, log_id=log_id, feedback=body.feedback)
    if log is None:
        logger.warning("chat_log_not_found", log_id=log_id)
        raise HTTPException(status_code=404, detail="Log not found")

    logger.info("chat_log_feedback_updated", log_id=log_id, feedback=body.feedback)
    return {"status": "success", "log_id": log_id, "feedback": body.feedback}


@router.get("/api/logs")
@limiter.limit(settings.rate_limit_logs_read)
async def get_chat_logs(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """List stored chat logs for review and eval analysis."""
    logs = await chat_log_repo.list_chat_logs(db)
    return {
        "logs": [
            {
                "id": str(log.id),
                "user_id": log.user_id,
                "question": log.question,
                "answer": log.answer,
                "latency_ms": log.latency_ms,
                "token_usage": log.token_usage,
                "feedback": log.feedback,
                "timestamp": log.created_at.isoformat(),
            }
            for log in logs
        ],
        "total": len(logs),
    }
