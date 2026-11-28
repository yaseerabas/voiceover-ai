"""Audio merging — concatenate chunk audio by order, inserting silence."""
import io
import logging

from pydub import AudioSegment

from app.services.tts import decode_audio

logger = logging.getLogger(__name__)


def merge_audio(
    audio_items: list[tuple[int, bytes, str]],
    output_format: str = "mp3",
    silence_ms: int = 350,
) -> tuple[bytes, float]:
    """Merge audio bytes in the given order (by chunk.order), not completion time.

    Args:
        audio_items: list of (order, audio_bytes, source_format), pre-sorted by order.
        output_format: target container (mp3/wav/flac/opus/pcm).
        silence_ms: silence inserted between adjacent chunks.

    Returns:
        (merged_audio_bytes, total_duration_ms)
    """
    segments: list[AudioSegment] = []
    for order, data, fmt in audio_items:
        try:
            seg = decode_audio(data, fmt)
        except Exception as exc:  # noqa: BLE001 — fail loudly on bad input
            raise ValueError(f"chunk order {order} is not decodable audio: {exc}") from exc
        segments.append(seg)

    if not segments:
        raise ValueError("no audio segments to merge")

    silence = AudioSegment.silent(duration=silence_ms) if silence_ms > 0 else None

    merged = segments[0]
    for seg in segments[1:]:
        if silence is not None:
            merged += silence
        merged += seg

    buffer = io.BytesIO()
    export_format = "raw" if output_format == "pcm" else output_format
    export_kwargs: dict = {"format": export_format}
    if output_format == "mp3":
        export_kwargs["bitrate"] = "192k"
    merged.export(buffer, **export_kwargs)
    return buffer.getvalue(), float(merged.duration_seconds * 1000)
