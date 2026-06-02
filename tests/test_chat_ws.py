"""WebSocket chat endpoint tests."""

from __future__ import annotations

from collections.abc import Iterator
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.api.auth import issue_token


@pytest.fixture()
def client() -> Iterator[TestClient]:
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


def test_websocket_rejects_invalid_token(client: TestClient) -> None:
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect("/ws/alice?token=invalid"):
            pass
    assert exc_info.value.code == 4001


def test_websocket_rejects_user_id_mismatch(client: TestClient) -> None:
    token, _ = issue_token("alice")
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect(f"/ws/bob?token={token}"):
            pass
    assert exc_info.value.code == 4001


def test_websocket_handles_user_message(client: TestClient) -> None:
    token, _ = issue_token("alice")

    with (
        patch(
            "app.api.chat_ws.get_ai_response",
            return_value={"output": "Hello, Alice", "token_usage": None},
        ),
        patch("app.api.chat_ws._persist_chat_log", new_callable=AsyncMock),
    ):
        with client.websocket_connect(f"/ws/alice?token={token}") as ws:
            ws.send_json({"type": "user_message", "message": "hello"})

            typing = ws.receive_json()
            assert typing == {"type": "typing"}

            response = ws.receive_json()
            assert response["type"] == "ai_response"
            assert response["message"] == "Hello, Alice"


def test_websocket_persists_chat_log(client: TestClient) -> None:
    token, _ = issue_token("alice")
    token_usage = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}

    with (
        patch(
            "app.api.chat_ws.get_ai_response",
            return_value={"output": "response", "token_usage": token_usage},
        ),
        patch("app.api.chat_ws._persist_chat_log", new_callable=AsyncMock) as mock_persist,
    ):
        with client.websocket_connect(f"/ws/alice?token={token}") as ws:
            ws.send_json({"type": "user_message", "message": "order lookup"})
            ws.receive_json()  # typing
            ws.receive_json()  # ai_response

    mock_persist.assert_awaited_once()
    kwargs = mock_persist.await_args.kwargs
    assert kwargs["user_id"] == "alice"
    assert kwargs["question"] == "order lookup"
    assert kwargs["answer"] == "response"
    assert kwargs["token_usage"] == token_usage
    assert isinstance(kwargs["latency_ms"], int)
    assert kwargs["latency_ms"] >= 0
    assert isinstance(kwargs["log_id"], str) and kwargs["log_id"]


def test_websocket_response_survives_persist_failure(client: TestClient) -> None:
    token, _ = issue_token("alice")

    mock_session = AsyncMock()
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=None)

    with (
        patch(
            "app.api.chat_ws.get_ai_response",
            return_value={"output": "response", "token_usage": None},
        ),
        patch("app.api.chat_ws.AsyncSessionLocal", return_value=mock_session),
        patch(
            "app.api.chat_ws.chat_log_repo.create_chat_log",
            new_callable=AsyncMock,
            side_effect=RuntimeError("DB down"),
        ),
    ):
        with client.websocket_connect(f"/ws/alice?token={token}") as ws:
            ws.send_json({"type": "user_message", "message": "hello"})
            ws.receive_json()  # typing
            response = ws.receive_json()
            assert response["type"] == "ai_response"
            assert response["message"] == "response"


def test_websocket_rejects_empty_message(client: TestClient) -> None:
    token, _ = issue_token("alice")

    with client.websocket_connect(f"/ws/alice?token={token}") as ws:
        ws.send_json({"type": "user_message", "message": "   "})
        response = ws.receive_json()
        assert response == {"type": "error", "message": "Empty message"}


def test_websocket_rejects_unknown_message_type(client: TestClient) -> None:
    token, _ = issue_token("alice")

    with client.websocket_connect(f"/ws/alice?token={token}") as ws:
        ws.send_json({"type": "ping"})
        response = ws.receive_json()
        assert response == {"type": "error", "message": "Unsupported message type"}


def test_websocket_rejects_malformed_json(client: TestClient) -> None:
    token, _ = issue_token("alice")

    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect(f"/ws/alice?token={token}") as ws:
            ws.send_text("{invalid-json")
            ws.receive_text()
    assert exc_info.value.code == 4002
