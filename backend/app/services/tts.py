"""TTS synthesis service — StepAudio 3 via the OpenAI-compatible API.

Docs: https://platform.stepfun.ai/docs/en/api-reference/audio/create-audio

StepFun-specific parameters (`instruction`, `language`, `volume`,
`sample_rate`, ...) are not part of the OpenAI SDK signature, so they are sent
through `extra_body` and merged into the request JSON.
"""
import io
import logging

from openai import OpenAI
from pydub import AudioSegment

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# StepAudio accepts these language codes. The intent stage produces human names
# ("English", "Japanese", ...), so map those back to codes. Unknown languages
# are omitted, which lets the API default to English.
_LANGUAGE_CODES = {
    "en": "en",
    "english": "en",
    "zh": "zh",
    "chinese": "zh",
    "mandarin": "zh",
    "ja": "ja",
    "japanese": "ja",
    "ko": "ko",
    "korean": "ko",
    "fr": "fr",
    "french": "fr",
    "es": "es",
    "spanish": "es",
}


class TTSResult:
    def __init__(self, audio: bytes, duration_ms: float, format: str):
        self.audio = audio
        self.duration_ms = duration_ms
        self.format = format


def language_code(language: str | None) -> str | None:
    """Map a human language name/code to a StepAudio language code."""
    if not language:
        return None
    return _LANGUAGE_CODES.get(language.strip().lower())


def decode_audio(audio_bytes: bytes, fmt: str) -> AudioSegment:
    """Decode TTS output into a pydub segment.

    PCM is headerless, so it needs explicit sample width / rate / channels.
    """
    if fmt == "pcm":
        return AudioSegment.from_raw(
            io.BytesIO(audio_bytes),
            sample_width=2,
            frame_rate=get_settings().step_tts_sample_rate,
            channels=1,
        )
    return AudioSegment.from_file(io.BytesIO(audio_bytes), format=fmt)


def synthesize(
    voice: str,
    instruction: str,
    text: str,
    response_format: str = "mp3",
    language: str | None = None,
    speed: float | None = None,
    volume: float | None = None,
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

    extra_body: dict = {
        # Keep the synthesis sample rate aligned with how raw PCM is decoded.
        "sample_rate": settings.step_tts_sample_rate,
    }
    if instruction:
        extra_body["instruction"] = instruction[: settings.step_tts_instruction_max_chars]
    code = language_code(language)
    if code:
        extra_body["language"] = code
    if speed is not None:
        extra_body["speed"] = speed
    if volume is not None:
        extra_body["volume"] = volume
    kwargs["extra_body"] = extra_body

    response = client.audio.speech.create(**kwargs)
    audio_bytes = response.read()

    duration_ms = 0.0
    try:
        segment = decode_audio(audio_bytes, response_format)
        duration_ms = float(segment.duration_seconds * 1000)
    except Exception as exc:  # noqa: BLE001 — duration is best-effort
        logger.warning("could not read duration for TTS chunk: %s", exc)

    return TTSResult(audio=audio_bytes, duration_ms=duration_ms, format=response_format)
