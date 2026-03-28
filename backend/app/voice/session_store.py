"""In-memory store for voice session state (session_id -> user_id, transcript, etc.)."""

import uuid
from dataclasses import dataclass, field
from typing import Any

# Session ID -> session data (MVP: in-memory; production: Redis/DB)
_sessions: dict[str, "VoiceSession"] = {}


@dataclass
class VoiceSession:
    """Voice recording session state."""

    session_id: str
    user_id: uuid.UUID
    transcript: str = ""
    is_recording: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


def create_session(user_id: uuid.UUID) -> str:
    """Create a new voice session and return session_id."""
    session_id = str(uuid.uuid4())
    _sessions[session_id] = VoiceSession(session_id=session_id, user_id=user_id)
    return session_id


def get_session(session_id: str) -> VoiceSession | None:
    """Get session by ID."""
    return _sessions.get(session_id)


def delete_session(session_id: str) -> None:
    """Remove session (e.g. after disconnect or timeout)."""
    _sessions.pop(session_id, None)


def update_session_transcript(session_id: str, transcript: str) -> None:
    """Update stored transcript for session (append or replace for final)."""
    s = _sessions.get(session_id)
    if s:
        s.transcript = transcript
