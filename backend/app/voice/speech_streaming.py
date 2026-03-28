"""Cloud Speech-to-Text streaming integration. Runs sync client in thread to avoid blocking."""

import asyncio
import logging
from queue import Empty, Queue
from threading import Thread

from google.cloud import speech

logger = logging.getLogger(__name__)

# Default: 16kHz mono LINEAR16 (browser MediaRecorder typically uses this)
DEFAULT_SAMPLE_RATE = 16000
DEFAULT_LANGUAGE = "en-US"

# Radiology phrase hints for better recognition
PHRASE_HINTS = [
    "CT scan",
    "MRI",
    "chest X-ray",
    "impression",
    "finding",
    "nodule",
    "opacity",
    "infiltrate",
    "consolidation",
    "atelectasis",
    "pleural effusion",
    "cardiomegaly",
    "no acute findings",
]


def _run_streaming_recognize(
    audio_queue: Queue,
    result_queue: Queue,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
    language_code: str = DEFAULT_LANGUAGE,
) -> None:
    """
    Run in a thread. Consumes audio from audio_queue, sends to Speech-to-Text,
    puts (text, is_final) into result_queue. Sends None when done.
    """
    try:
        client = speech.SpeechClient()
        config = speech.RecognitionConfig(
            encoding=speech.RecognitionConfig.AudioEncoding.LINEAR16,
            sample_rate_hertz=sample_rate,
            language_code=language_code,
            enable_automatic_punctuation=True,
            speech_contexts=[
                speech.SpeechContext(phrases=PHRASE_HINTS),
            ],
        )
        streaming_config = speech.StreamingRecognitionConfig(
            config=config,
            interim_results=True,
        )

        def request_generator():
            # First request: config only
            yield speech.StreamingRecognizeRequest(streaming_config=streaming_config)
            # Subsequent: audio chunks
            while True:
                chunk = audio_queue.get()
                if chunk is None:
                    break
                if isinstance(chunk, bytes) and len(chunk) > 0:
                    yield speech.StreamingRecognizeRequest(audio_content=chunk)

        responses = client.streaming_recognize(request_generator())

        for response in responses:
            if not response.results:
                continue
            result = response.results[0]
            if not result.alternatives:
                continue
            transcript = result.alternatives[0].transcript
            result_queue.put({"text": transcript, "is_final": result.is_final})

    except Exception as e:
        logger.exception("Speech-to-Text streaming error: %s", e)
        result_queue.put({"error": str(e)})
    finally:
        result_queue.put(None)


async def stream_speech_to_text(
    audio_queue: Queue,
    result_queue: Queue,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
):
    """
    Start streaming recognition in a thread. Drain result_queue and yield (text, is_final).
    """
    thread = Thread(
        target=_run_streaming_recognize,
        args=(audio_queue, result_queue),
        kwargs={"sample_rate": sample_rate},
    )
    thread.start()

    while True:
        result = await asyncio.to_thread(result_queue.get)
        if result is None:
            break
        if "error" in result:
            raise RuntimeError(result["error"])
        text = result.get("text", "")
        is_final = result.get("is_final", False)
        yield text, is_final

    thread.join(timeout=5)
