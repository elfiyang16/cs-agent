"""WebSocket chat endpoint and connection manager."""

from __future__ import annotations

import asyncio
import time
from typing import Any

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.agent.cache import get_cached_response, set_cached_response
from app.agent.rag import get_ai_response
from app.api.auth import verify_token
from app.api.middleware import is_within_budget, record_token_spend
from app.config import settings
from app.observability.logger import bind_request_context, generate_request_id, get_logger
from app.observability.metrics import (
    ai_response_latency_seconds,
    ai_response_total,
    record_token_usage,
    semantic_cache_hits_total,
    token_budget_exceeded_total,
    ws_active_connections,
)
from app.storage.database import AsyncSessionLocal
from app.storage.repositories import chat_log_repo

logger = get_logger()

router = APIRouter()

_WS_CLOSE_UNAUTHORIZED = 4001
_WS_CLOSE_INVALID_PAYLOAD = 4002

_llm_semaphore: asyncio.Semaphore | None = None


def _get_llm_semaphore() -> asyncio.Semaphore:
    """Lazily initialize the semaphore that limits concurrent LLM calls."""
    global _llm_semaphore
    if _llm_semaphore is None:
        _llm_semaphore = asyncio.Semaphore(settings.max_concurrent_llm)
    return _llm_semaphore


class WebSocketManager:
    """Track active WebSocket connections by user ID."""

    def __init__(self) -> None:
        """Initialize the connection map."""
        self._connections: dict[str, set[WebSocket]] = {}
        self._lock = asyncio.Lock()

    async def connect(self, user_id: str, websocket: WebSocket) -> None:
        """Accept a client connection and add it to the active set."""
        await websocket.accept()
        async with self._lock:
            self._connections.setdefault(user_id, set()).add(websocket)

    async def disconnect(self, user_id: str, websocket: WebSocket) -> None:
        """Remove a connection from the active set."""
        async with self._lock:
            sessions = self._connections.get(user_id)
            if sessions is None:
                return
            sessions.discard(websocket)
            if not sessions:
                del self._connections[user_id]

    async def send_personal(self, user_id: str, message: dict[str, Any]) -> None:
        """Send a JSON message to all active connections for a user."""
        async with self._lock:
            sessions = list(self._connections.get(user_id, set()))
        for ws in sessions:
            try:
                await ws.send_json(message)
            except Exception:
                logger.exception("WebSocket send failed", user_id=user_id)

    def active_user_count(self) -> int:
        """Return the number of unique users with active connections."""
        return len(self._connections)


manager = WebSocketManager()


async def _handle_user_message(session_id: str, message: str) -> dict[str, Any]:
    """Run the agent behind a concurrency semaphore."""
    semaphore = _get_llm_semaphore()
    async with semaphore:
        return await get_ai_response(message, session_id)


async def _persist_chat_log(
    *,
    log_id: str,
    user_id: str,
    question: str,
    answer: str,
    latency_ms: int,
    token_usage: dict[str, Any] | None,
) -> None:
    """Persist a conversation log row to PostgreSQL. Failures do not block chat."""
    try:
        async with AsyncSessionLocal() as db:
            await chat_log_repo.create_chat_log(
                db,
                log_id=log_id,
                user_id=user_id,
                question=question,
                answer=answer,
                latency_ms=latency_ms,
                token_usage=token_usage,
            )
    except Exception:
        logger.exception("failed to persist chat_log", user_id=user_id, log_id=log_id)


@router.websocket("/ws/{user_id}")
async def chat_websocket(
    websocket: WebSocket,
    user_id: str,
    token: str = Query(..., description="JWT access token"),
) -> None:
    """User chat WebSocket endpoint."""
    connection_id = generate_request_id()
    bind_request_context(connection_id)

    try:
        token_user_id = verify_token(token)
    except ValueError as exc:
        logger.warning("WebSocket authentication failed", user_id=user_id, reason=str(exc))
        await websocket.close(code=_WS_CLOSE_UNAUTHORIZED)
        return

    if token_user_id != user_id:
        logger.warning(
            "WebSocket user_id mismatch",
            url_user_id=user_id,
            token_user_id=token_user_id,
        )
        await websocket.close(code=_WS_CLOSE_UNAUTHORIZED)
        return

    await manager.connect(user_id, websocket)
    ws_active_connections.inc()
    logger.info("WebSocket connected", user_id=user_id)

    try:
        while True:
            try:
                payload = await websocket.receive_json()
            except WebSocketDisconnect:
                raise
            except Exception:
                logger.warning("Invalid JSON message", user_id=user_id)
                await websocket.close(code=_WS_CLOSE_INVALID_PAYLOAD)
                return

            message_type = payload.get("type")
            if message_type != "user_message":
                await websocket.send_json({"type": "error", "message": "Unsupported message type"})
                continue

            user_message = payload.get("message", "")
            if not isinstance(user_message, str) or not user_message.strip():
                await websocket.send_json({"type": "error", "message": "Empty message"})
                continue

            # Create a per-message request ID so logs and chat_logs can be correlated.
            message_id = generate_request_id()
            bind_request_context(message_id)

            # 1. Check exact-match response cache before spending LLM tokens.
            cached_output = await get_cached_response(user_message, user_id=user_id)
            if cached_output is not None:
                semantic_cache_hits_total.inc()
                ai_response_total.labels(status="success").inc()
                logger.info("cache hit response returned", user_id=user_id)
                await websocket.send_json({"type": "ai_response", "message": cached_output})
                # Cache hits are still persisted so the audit trail is complete.
                await _persist_chat_log(
                    log_id=message_id,
                    user_id=user_id,
                    question=user_message,
                    answer=cached_output,
                    latency_ms=0,
                    token_usage=None,
                )
                continue

            # 2. Check the daily token budget.
            if not await is_within_budget(user_id):
                token_budget_exceeded_total.inc()
                await websocket.send_json(
                    {
                        "type": "error",
                        "message": (
                            "You have reached today's token budget. Please try again tomorrow."
                        ),
                    }
                )
                continue

            # 3. Call the agent.
            await websocket.send_json({"type": "typing"})

            start_time = time.time()
            with ai_response_latency_seconds.time():
                result = await _handle_user_message(connection_id, user_message)
            latency_ms = round((time.time() - start_time) * 1000)

            token_usage = result.get("token_usage")
            record_token_usage(token_usage)
            # get_ai_response catches LLM exceptions and returns a fallback response,
            # so the explicit error flag is the reliable metric branch.
            is_error = result.get("error", False)
            status_label = "error" if is_error else "success"
            ai_response_total.labels(status=status_label).inc()

            logger.info("AI response generated", user_id=user_id, latency_ms=latency_ms)

            # 4. Cache successful responses and record token spend.
            if not is_error:
                await set_cached_response(user_message, result["output"], user_id=user_id)
                if token_usage:
                    await record_token_spend(user_id, token_usage.get("total_tokens", 0))

            await _persist_chat_log(
                log_id=message_id,
                user_id=user_id,
                question=user_message,
                answer=result["output"],
                latency_ms=latency_ms,
                token_usage=token_usage,
            )

            await websocket.send_json({"type": "ai_response", "message": result["output"]})

    except WebSocketDisconnect:
        logger.info("WebSocket disconnected", user_id=user_id)
    except Exception:
        ai_response_total.labels(status="error").inc()
        logger.exception("WebSocket handler error", user_id=user_id)
    finally:
        await manager.disconnect(user_id, websocket)
        ws_active_connections.dec()
