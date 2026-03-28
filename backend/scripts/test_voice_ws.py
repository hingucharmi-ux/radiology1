"""
Manual WebSocket voice test script.

Usage:
  1. Start the server: uvicorn app.main:app --reload
  2. Run: python -m scripts.test_voice_ws

  Or with custom base URL:
  BASE_URL=http://localhost:8000 python -m scripts.test_voice_ws

Requires: pip install websockets httpx
"""

import asyncio
import json
import os
import sys

try:
    import httpx
    import websockets
except ImportError:
    print("Install dependencies: pip install websockets httpx")
    sys.exit(1)

BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8000")
WS_URL = BASE_URL.replace("http://", "ws://").replace("https://", "wss://")


async def main() -> None:
    print("=== Voice WebSocket Manual Test ===\n")
    print(f"Base URL: {BASE_URL}")
    print(f"WS URL:   {WS_URL}\n")

    # 1. Register (self-contained; avoids seed_data and .local email validation)
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=10) as client:
        print("1. Registering test user...")
        reg = await client.post(
            "/api/auth/register",
            json={
                "email": "test_voice_ws@example.com",
                "password": "password123",
                "name": "Voice Test User",
                "role": "doctor",
            },
        )
        if reg.status_code not in (200, 201):
            print(f"   Register failed: {reg.status_code} {reg.text}")
            return
        token = reg.json()["access_token"]
        print("   OK - got access token\n")

        # 2. Start voice session
        print("2. Starting voice session...")
        start = await client.post(
            "/api/voice/start-session",
            headers={"Authorization": f"Bearer {token}"},
        )
        if start.status_code != 200:
            print(f"   Failed: {start.status_code} {start.text}")
            return
        session_id = start.json()["session_id"]
        print(f"   OK - session_id: {session_id}\n")

    # 3. Connect WebSocket
    ws_path = f"/ws/voice/{session_id}?token={token}"
    print(f"3. Connecting WebSocket: {WS_URL}{ws_path}")

    async with websockets.connect(WS_URL + ws_path) as ws:
        print("   Connected!\n")

        # 4. Send start_recording
        print("4. Sending start_recording...")
        await ws.send(json.dumps({"type": "start_recording"}))
        print("   Sent\n")

        # 5. Send stop_recording (no audio - tests flow only)
        print("5. Sending stop_recording...")
        await ws.send(json.dumps({"type": "stop_recording"}))
        print("   Sent\n")

        # 6. Receive messages
        print("6. Receiving messages (timeout 15s):")
        try:
            async for msg in ws:
                if isinstance(msg, str):
                    data = json.loads(msg)
                    msg_type = data.get("type", "?")
                    if msg_type == "transcription_update":
                        print(f"   - transcription_update: {data.get('text', '')!r} (final={data.get('is_final')})")
                    elif msg_type == "transcription_complete":
                        print(f"   - transcription_complete: {data.get('text', '')!r}")
                        print("\n   SUCCESS - WebSocket flow completed!")
                        break
                    elif msg_type == "error":
                        print(f"   - error: {data.get('message')}")
                    else:
                        print(f"   - {data}")
                else:
                    print(f"   - binary: {len(msg)} bytes")
        except asyncio.TimeoutError:
            print("   Timeout waiting for transcription_complete")

    print("\n=== Test complete ===")


if __name__ == "__main__":
    asyncio.run(main())
