"""TTS synthesis service — StepAudio 2.5 via OpenAI-compatible API."""
import io
import logging

from openai import OpenAI
from pydub import AudioSegment

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class TTSResult:
    def __init__(self, audio: bytes, duration_ms: float, format: str):
        self.audio = audio
        self.duration_ms = duration_ms
        self.format = format


def synthesize(
    voice: str,
    instruction: str,
    text: str,
    response_format: str = "mp3",
) -> TTSResult:
    """Synthesize speech for one chunk. Returns raw audio bytes + duration."""
    settings = get_settings()
    client = OpenAI(api_key=settings.step_api_key, base_url=settings.step_base_url)

    kwargs: dict = {
        "model": settings.step_tts_model,
        "voice": voice,
        "input": text,
        "response_format": response_format,
    }
    if instruction:
        kwargs["extra_body"] = {"instruction": instruction}

    response = client.audio.speech.create(**kwargs)
    audio_bytes = response.read()

    duration_ms = 0.0
    try:
        segment = AudioSegment.from_file(io.BytesIO(audio_bytes), format=response_format)
        duration_ms = float(segment.duration_seconds * 1000)
    except Exception as exc:  # noqa: BLE001 — duration is best-effort
        logger.warning("could not read duration for TTS chunk: %s", exc)

    return TTSResult(audio=audio_bytes, duration_ms=duration_ms, format=response_format)
