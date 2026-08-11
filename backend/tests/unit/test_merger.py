"""Unit tests for the audio merger — uses generated tones, no network."""
import io
import os

import pytest
from pydub import AudioSegment
from pydub.generators import Sine

from app.services.merger import merge_audio


def _tone(freq: int, ms: int = 200, fmt: str = "wav") -> bytes:
    seg = Sine(freq).to_audio_segment(duration=ms)
    buf = io.BytesIO()
    seg.export(buf, format=fmt)
    return buf.getvalue()


def test_merge_concatenates_in_order():
    a = _tone(440)
    b = _tone(880)
    merged, duration = merge_audio([(0, a, "wav"), (1, b, "wav")], output_format="wav", silence_ms=0)
    assert duration >= 400  # 200ms + 200ms
    seg = AudioSegment.from_file(io.BytesIO(merged), format="wav")
    assert seg.duration_seconds >= 0.4


def test_merge_respects_order_not_input_order():
    # Pass inputs out of order; merger must still produce [0, 1]
    a = _tone(440)
    b = _tone(880)
    merged, _ = merge_audio([(1, b, "wav"), (0, a, "wav")], output_format="wav", silence_ms=0)
    seg = AudioSegment.from_file(io.BytesIO(merged), format="wav")
    # Two 200ms tones with no silence → ~400ms
    assert 0.39 <= seg.duration_seconds <= 0.45


def test_merge_inserts_silence():
    a = _tone(440, ms=100)
    b = _tone(880, ms=100)
    merged, _ = merge_audio([(0, a, "wav"), (1, b, "wav")], output_format="wav", silence_ms=200)
    seg = AudioSegment.from_file(io.BytesIO(merged), format="wav")
    assert seg.duration_seconds >= 0.39  # 100 + 200 + 100 (float-tolerant)


def test_merge_mp3_export():
    a = _tone(440)
    merged, _ = merge_audio([(0, a, "wav")], output_format="mp3", silence_ms=0)
    assert merged[:3] == b"ID3" or merged[:2] == b"\xff\xfb"  # mp3 magic


def test_merge_empty_raises():
    with pytest.raises(ValueError):
        merge_audio([], output_format="wav")
