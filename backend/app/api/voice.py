"""Voice session and WebSocket API for real-time speech-to-text."""

import asyncio
import base64
import json
import logging
from queue import Queue
from uuid import UUID

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from app.auth.dependencies import get_current_user
from app.auth.jwt import decode_token
from app.models.user import User
from app.config import get_settings
from app.voice.session_store import (
    create_session,
    get_session,
    update_session_transcript,
)
from app.voice.speech_streaming import stream_speech_to_text

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/voice", tags=["Voice"])


class StartSessionResponse(BaseModel):
    """Response for start-session."""

    session_id: str


@router.post("/start-session", response_model=StartSessionResponse)
async def start_voice_session(
    current_user: User = Depends(get_current_user),
) -> StartSessionResponse:
    """
    Create a voice session. Returns session_id to use for WebSocket connection.
    Connect to: ws://host/ws/voice/{session_id}?token=YOUR_ACCESS_TOKEN
    """
    session_id = create_session(current_user.id)
    return StartSessionResponse(session_id=session_id)


def _get_user_from_token(token: str) -> UUID | None:
    """Validate JWT and return user_id. Returns None if invalid."""
    payload = decode_token(token)
    if not payload or payload.get("type") != "access":
        return None
    sub = payload.get("sub")
    if not sub:
        return None
    try:
        return UUID(sub)
    except ValueError:
        return None


# WebSocket handler - mounted at /ws/voice/{session_id} in main.py
async def websocket_voice(
    websocket: WebSocket,
    session_id: str,
) -> None:
    """
    WebSocket for real-time voice transcription.
    Query param: token=JWT_ACCESS_TOKEN (required)
    Messages:
      Client -> Server: {"type":"start_recording"} | {"type":"stop_recording"} | {"type":"audio_chunk","data":"base64"} | binary
      Server -> Client: {"type":"transcription_update","text":"...","is_final":bool} | {"type":"error","message":"..."}
    """
    # Get token from query string
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=4001)
        return

    user_id = _get_user_from_token(token)
    if not user_id:
        await websocket.close(code=4001)
        return

    session = get_session(session_id)
    if not session or session.user_id != user_id:
        await websocket.close(code=4004)
        return

    await websocket.accept()

    audio_queue: Queue = Queue()
    result_queue: Queue = Queue()
    stream_task = None
    full_transcript_parts: list[str] = []
    audio_buffer: bytearray = bytearray()  # Phase 9: buffer for GCS upload

    try:
        while True:
            try:
                data = await websocket.receive()
            except WebSocketDisconnect:
                break

            if "text" in data:
                try:
                    msg = json.loads(data["text"])
                except json.JSONDecodeError:
                    await websocket.send_json({"type": "error", "message": "Invalid JSON"})
                    continue

                msg_type = msg.get("type")
                if msg_type == "start_recording":
                    if stream_task is not None:
                        await websocket.send_json({"type": "error", "message": "Already recording"})
                        continue
                    full_transcript_parts = []
                    audio_buffer.clear()
                    audio_queue.queue.clear()
                    result_queue.queue.clear()
                    stream_task = asyncio.create_task(
                        _handle_stream(audio_queue, result_queue, websocket, full_transcript_parts)
                    )
                    session.is_recording = True

                elif msg_type == "stop_recording":
                    session.is_recording = False
                    audio_queue.put(None)
                    if stream_task:
                        try:
                            await asyncio.wait_for(stream_task, timeout=30)
                        except asyncio.TimeoutError:
                            pass
                        stream_task = None
                    final_transcript = " ".join(full_transcript_parts).strip()
                    update_session_transcript(session_id, final_transcript)
                    payload: dict = {"type": "transcription_complete", "text": final_transcript}
                    # Phase 9: upload audio to GCS if configured
                    settings = get_settings()
                    if settings.CLOUD_STORAGE_BUCKET_AUDIO and audio_buffer:
                        try:
                            from app.services.storage import upload_audio_to_gcs
                            gs_url = upload_audio_to_gcs(
                                bucket_name=settings.CLOUD_STORAGE_BUCKET_AUDIO,
                                audio_bytes=bytes(audio_buffer),
                            )
                            payload["audio_url"] = gs_url
                        except RuntimeError as e:
                            logger.warning("Audio GCS upload failed: %s", e)
                    await websocket.send_json(payload)

                elif msg_type == "audio_chunk":
                    b64 = msg.get("data", "")
                    if b64:
                        try:
                            audio_bytes = base64.b64decode(b64)
                            audio_queue.put(audio_bytes)
                            audio_buffer.extend(audio_bytes)
                        except Exception as e:
                            await websocket.send_json({"type": "error", "message": str(e)})

            elif "bytes" in data:
                chunk = data["bytes"]
                audio_queue.put(chunk)
                audio_buffer.extend(chunk)

    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.exception("WebSocket error: %s", e)
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass
    finally:
        if stream_task and not stream_task.done():
            stream_task.cancel()
        audio_queue.put(None)
        if session:
            session.is_recording = False


async def _handle_stream(
    audio_queue: Queue,
    result_queue: Queue,
    websocket: WebSocket,
    full_transcript_parts: list[str],
) -> None:
    """Run streaming recognition and send updates to WebSocket."""
    try:
        async for text, is_final in stream_speech_to_text(audio_queue, result_queue):
            await websocket.send_json({
                "type": "transcription_update",
                "text": text,
                "is_final": is_final,
            })
            if is_final and text:
                full_transcript_parts.append(text)
    except RuntimeError as e:
        await websocket.send_json({"type": "error", "message": str(e)})
    except Exception as e:
        logger.exception("Stream error: %s", e)
        await websocket.send_json({"type": "error", "message": str(e)})
