"""API endpoint tests for health, metrics, logs, and feedback."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client():
    with (
        patch("app.main.initialize_rag", new_callable=AsyncMock),
        patch("app.main.initialize_redis", new_callable=AsyncMock),
        patch("app.main.close_redis", new_callable=AsyncMock),
        patch("app.main.engine") as mock_engine,
    ):
        mock_conn = AsyncMock()
        mock_conn.__aenter__ = AsyncMock(return_value=mock_conn)
        mock_conn.__aexit__ = AsyncMock(return_value=None)
        mock_conn.execute = AsyncMock(return_value=None)
        mock_engine.connect.return_value = mock_conn
        mock_engine.dispose = AsyncMock()

        from app.main import app

        with TestClient(app) as c:
            yield c


def test_root_returns_liveness(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "Server is running"


def _patch_health_engine_ok() -> Any:
    mock_conn = AsyncMock()
    mock_conn.__aenter__ = AsyncMock(return_value=mock_conn)
    mock_conn.__aexit__ = AsyncMock(return_value=None)
    mock_conn.execute = AsyncMock(return_value=None)
    mock_engine = MagicMock()
    mock_engine.connect.return_value = mock_conn
    return patch("app.api.health.engine", mock_engine)


def test_health_returns_dependency_status(client: TestClient) -> None:
    with (
        _patch_health_engine_ok(),
        patch("app.api.health.redis_client.ping", new_callable=AsyncMock, return_value=True),
    ):
        response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["dependencies"] == {"postgres": "ok", "redis": "ok"}


def test_health_returns_503_when_redis_down(client: TestClient) -> None:
    with (
        _patch_health_engine_ok(),
        patch("app.api.health.redis_client.ping", new_callable=AsyncMock, return_value=False),
    ):
        response = client.get("/health")
    assert response.status_code == 503
    data = response.json()
    assert data["status"] == "degraded"
    assert data["dependencies"]["redis"] == "unavailable"
    assert data["dependencies"]["postgres"] == "ok"


def test_health_returns_503_when_redis_raises(client: TestClient) -> None:
    with (
        _patch_health_engine_ok(),
        patch(
            "app.api.health.redis_client.ping",
            new_callable=AsyncMock,
            side_effect=ConnectionError("connection refused"),
        ),
    ):
        response = client.get("/health")
    assert response.status_code == 503
    data = response.json()
    assert data["status"] == "degraded"
    assert data["dependencies"]["redis"] == "unavailable"


def test_metrics_endpoint_exposes_prometheus_format(client: TestClient) -> None:
    response = client.get("/metrics")
    assert response.status_code == 200
    body = response.text
    assert "ws_active_connections" in body
    assert "ai_response_latency_seconds" in body


def test_metrics_requires_bearer_token_when_configured(client: TestClient) -> None:
    with patch("app.api.metrics.settings.metrics_bearer_token", "secret-token-123"):
        unauthorized = client.get("/metrics")
        assert unauthorized.status_code == 401

        wrong = client.get("/metrics", headers={"Authorization": "Bearer nope"})
        assert wrong.status_code == 401

        ok = client.get("/metrics", headers={"Authorization": "Bearer secret-token-123"})
        assert ok.status_code == 200


@patch("app.api.logs.chat_log_repo.list_chat_logs", new_callable=AsyncMock, return_value=[])
def test_get_chat_logs_empty(mock_list, client: TestClient) -> None:
    response = client.get("/api/logs")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 0
    assert data["logs"] == []


@patch("app.api.logs.chat_log_repo.update_feedback", new_callable=AsyncMock, return_value=None)
def test_feedback_not_found(mock_update, client: TestClient) -> None:
    response = client.put(
        "/api/logs/00000000-0000-0000-0000-000000000000/feedback",
        json={"feedback": "up"},
    )
    assert response.status_code == 404


def test_feedback_rejects_invalid_value(client: TestClient) -> None:
    response = client.put(
        "/api/logs/00000000-0000-0000-0000-000000000000/feedback",
        json={"feedback": "maybe"},
    )
    assert response.status_code == 422


def test_webhook_endpoint_removed(client: TestClient) -> None:
    response = client.post("/webhook", json={})
    assert response.status_code == 404
