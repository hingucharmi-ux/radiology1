import os
import mimetypes
import requests
from dotenv import load_dotenv

load_dotenv()

HF_TOKEN = os.getenv("HF_TOKEN")

if not HF_TOKEN:
    raise RuntimeError("HF_TOKEN missing in .env file")

WHISPER_URL = "https://router.huggingface.co/hf-inference/models/openai/whisper-large-v3"


def _content_type_for(path: str) -> str:
    guessed, _ = mimetypes.guess_type(path)
    if guessed and guessed.startswith("audio/"):
        return guessed
    return "audio/webm"


def speech_to_text(audio_path):
    try:
        content_type = _content_type_for(audio_path)
        with open(audio_path, "rb") as f:
            response = requests.post(
                WHISPER_URL,
                headers={
                    "Authorization": f"Bearer {HF_TOKEN}",
                    "Content-Type": content_type,
                },
                data=f,
                timeout=120,
            )

        print("Whisper Status:", response.status_code)
        print("Whisper Response:", response.text)

        if response.status_code != 200:
            return f"Whisper Error: {response.text}"

        return response.json().get("text", "")

    except Exception as e:
        return f"Whisper Exception: {str(e)}"
