"""Structured JSON logging utilities."""

from __future__ import annotations

import logging
import sys
import uuid

import structlog
from structlog.typing import FilteringBoundLogger


def setup_logging() -> None:
    """Configure structlog and standard logging."""
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=True,
    )

    logging.basicConfig(
        format="%(message)s",
        level=logging.INFO,
        handlers=[logging.StreamHandler(sys.stdout)],
        force=True,
    )


def get_logger(**kwargs: object) -> FilteringBoundLogger:
    """Return a structlog logger."""
    return structlog.get_logger(**kwargs)


def generate_request_id() -> str:
    """Generate a request correlation ID."""
    return str(uuid.uuid4())


def bind_request_context(request_id: str) -> None:
    """Bind the request ID to structlog context variables."""
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(request_id=request_id)
