"""Application settings loaded from environment variables."""

from __future__ import annotations

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings

load_dotenv()


class Settings(BaseSettings):
    """Runtime configuration for the agent service."""

    # OpenAI
    openai_api_key: str

    # Agent
    llm_model: str = "gpt-4o-mini"
    llm_temperature: float = 0.0
    chunk_size: int = 500
    chunk_overlap: int = 0

    # LLM reliability controls
    llm_timeout_seconds: float = Field(30.0, gt=0)
    llm_max_retries: int = Field(3, ge=0)

    # PostgreSQL
    postgres_url: str = "postgresql+psycopg://cs_agent:cs_agent_pw@localhost:5432/cs_agent"

    # Redis
    redis_url: str = "redis://localhost:6379/0"
    session_ttl_seconds: int = 86400  # 24 hours

    # JWT authentication
    jwt_secret_key: str = Field(..., min_length=32)
    jwt_expire_minutes: int = Field(60, ge=1)

    # LLM concurrency limit
    max_concurrent_llm: int = Field(50, ge=1)

    # Rate limiting
    rate_limit_enabled: bool = True
    rate_limit_dev_token: str = "10/minute"
    rate_limit_logs_read: str = "60/minute"
    rate_limit_logs_feedback: str = "30/minute"

    # Optional bearer token for the metrics endpoint
    metrics_bearer_token: str = ""

    # Semantic cache TTL in seconds. Set to 0 to disable.
    semantic_cache_ttl_seconds: int = Field(3600, ge=0)
    # Maximum number of chat history messages to keep.
    history_max_messages: int = Field(20, ge=2)
    # Daily model token budget per user. Set to 0 for unlimited.
    token_budget_daily: int = Field(0, ge=0)

    # Server
    debug: bool = False

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
