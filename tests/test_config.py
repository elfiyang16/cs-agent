"""Configuration loading tests."""

from app.config import settings


def test_settings_loads() -> None:
    assert settings.llm_model == "gpt-4o-mini"
    assert settings.llm_temperature == 0.0
    assert settings.chunk_size == 500
    assert settings.chunk_overlap == 0


def test_settings_has_required_fields() -> None:
    assert settings.openai_api_key
    assert settings.jwt_secret_key


def test_llm_reliability_defaults() -> None:
    assert settings.llm_timeout_seconds > 0
    assert settings.llm_max_retries >= 0


def test_rate_limit_settings_present() -> None:
    for value in (
        settings.rate_limit_dev_token,
        settings.rate_limit_logs_read,
        settings.rate_limit_logs_feedback,
    ):
        assert "/" in value
        count, _, window = value.partition("/")
        assert count.isdigit()
        assert window in {"second", "minute", "hour", "day"}
