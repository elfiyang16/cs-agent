"""FastAPI application entrypoint for the customer support agent."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from sqlalchemy import text

from app.agent.rag import initialize_rag
from app.api.auth import router as auth_router
from app.api.chat_ws import router as chat_ws_router
from app.api.health import router as health_router
from app.api.logs import router as logs_router
from app.api.metrics import router as metrics_router
from app.api.rate_limit import limiter
from app.observability.logger import get_logger, setup_logging
from app.storage.database import engine
from app.storage.redis_client import close_redis, initialize_redis

setup_logging()
logger = get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Initialize and close shared application dependencies."""
    logger.info("application_starting")

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        logger.info("postgres_ready")
    except Exception:
        logger.exception("postgres_startup_failed")
        raise

    try:
        await initialize_redis()
        logger.info("redis_ready")
    except Exception:
        logger.exception("redis_startup_failed")
        raise

    try:
        await initialize_rag()
        logger.info("rag_ready")
    except Exception:
        logger.exception("rag_startup_failed")
        raise

    yield

    logger.info("application_stopping")
    await close_redis()
    await engine.dispose()


app = FastAPI(
    title="Agent Eval",
    description="Real-time AI customer support agent",
    version="2.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict this to the frontend domain in production
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(metrics_router)
app.include_router(logs_router)
app.include_router(auth_router)
app.include_router(chat_ws_router)
