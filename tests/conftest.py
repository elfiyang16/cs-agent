"""Shared test environment configuration."""

from __future__ import annotations

import os

# Defaults required before importing application settings.
os.environ.setdefault("OPENAI_API_KEY", "test_openai_key")
os.environ.setdefault("POSTGRES_URL", "postgresql+psycopg://cs_agent:pw@localhost:5432/cs_agent")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("JWT_SECRET_KEY", "test_jwt_secret_key_at_least_32_chars_long")
# Disable rate limits in endpoint tests.
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
