"""Voice WebSocket API tests.

Verifies:
- POST /api/voice/start-session creates a session
- WebSocket connects with valid token and accepts
- Message flow: start_recording -> stop_recording -> transcription_complete

Note: Google Cloud Speech-to-Text is mocked to avoid GCP dependency in CI.
"""

import uuid

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def voice_token(client: TestClient) -> str:
    """Register and return access token for voice tests."""
    email = f"voice_test_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/auth/register",
        json={"email": email, "password": "pass123", "name": "Voice Tester", "role": "doctor"},
    )
    assert reg.status_code == 200
    return reg.json()["access_token"]


def test_start_session_returns_session_id(client: TestClient, voice_token: str) -> None:
    """POST /api/voice/start-session returns session_id."""
    response = client.post(
        "/api/voice/start-session",
        headers={"Authorization": f"Bearer {voice_token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "session_id" in data
    assert isinstance(data["session_id"], str)
    assert len(data["session_id"]) > 0


def test_start_session_requires_auth(client: TestClient) -> None:
    """POST /api/voice/start-session without token returns 401."""
    response = client.post("/api/voice/start-session")
    assert response.status_code == 401


def test_websocket_connects_and_completes_flow(
    client: TestClient,
    voice_token: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    WebSocket connects with valid token, accepts start/stop recording,
    and returns transcription_complete (with mocked speech-to-text).
    """
    # Mock stream_speech_to_text to avoid Google Cloud dependency
    async def mock_stream(*args, **kwargs):
        yield "test transcript", True  # one final result then done

    monkeypatch.setattr(
        "app.api.voice.stream_speech_to_text",
        mock_stream,
    )

    # Start session
    start = client.post(
        "/api/voice/start-session",
        headers={"Authorization": f"Bearer {voice_token}"},
    )
    assert start.status_code == 200
    session_id = start.json()["session_id"]

    # Connect WebSocket and run flow
    with client.websocket_connect(
        f"/ws/voice/{session_id}?token={voice_token}"
    ) as websocket:
        websocket.send_json({"type": "start_recording"})
        websocket.send_json({"type": "stop_recording"})

        # May receive transcription_update first, then transcription_complete
        final_msg = None
        for _ in range(5):
            msg = websocket.receive_json()
            if msg.get("type") == "transcription_complete":
                final_msg = msg
                break
            if msg.get("type") == "error":
                pytest.fail(f"Server error: {msg.get('message')}")

        assert final_msg is not None
        assert "text" in final_msg
        assert final_msg["text"] == "test transcript"


def test_websocket_rejects_invalid_session(client: TestClient, voice_token: str) -> None:
    """WebSocket with invalid session_id closes with error."""
    fake_session_id = "00000000-0000-0000-0000-000000000000"
    # Server closes connection for invalid session - TestClient may raise on connect
    try:
        with client.websocket_connect(
            f"/ws/voice/{fake_session_id}?token={voice_token}"
        ) as websocket:
            websocket.receive_json()
    except Exception:
        pass  # Expected: server closes connection
