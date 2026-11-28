"""Integration tests — full API flow with external services mocked via respx.

The orchestrator's SessionLocal is swapped to the test session in conftest, so
the whole pipeline runs eagerly and in-process against the in-memory SQLite DB.
"""
import base64
import json
import os

import pytest
import respx

STEP_BASE = "https://api.stepfun.ai/v1"


def _chat_response(content: str, model: str = "step-3.5-flash") -> dict:
    return {
        "id": "chatcmpl-test",
        "object": "chat.completion",
        "created": 0,
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20},
    }


INTENT_JSON = json.dumps(
    {
        "content_type": "podcast",
        "research_required": False,
        "language": "English",
        "duration": "2 minutes",
        "voice_style": "Professional",
    }
)

SCRIPT_JSON = json.dumps(
    {
        "title": "AI Agents for Developers",
        "language": "English",
        "estimated_duration": 120,
        "segments": [
            {
                "id": 1,
                "speaker": "Narrator",
                "instruction": "Warm and energetic",
                "text": "Welcome everyone. Today we explore AI agents.",
            },
            {
                "id": 2,
                "speaker": "Narrator",
                "instruction": "Warm and energetic",
                "text": "They are changing how software gets built.",
            },
        ],
    }
)


def _mock_stepfun(router: respx.MockRouter) -> None:
    # Two chat completions: intent then script
    router.post(f"{STEP_BASE}/chat/completions").mock(
        side_effect=[
            respx.MockResponse(200, json=_chat_response(INTENT_JSON)),
            respx.MockResponse(200, json=_chat_response(SCRIPT_JSON, model="step-3.7-flash")),
        ]
    )
    # TTS returns a small real wav so the merger can decode it
    router.post(f"{STEP_BASE}/audio/speech").mock(
        side_effect=lambda request: respx.MockResponse(200, content=_small_wav())
    )


def _small_wav() -> bytes:
    """A 0.2s 440Hz sine wav encoded without ffmpeg (Python wave module)."""
    import struct
    import wave

    buf = io = __import__("io").BytesIO()
    rate = 16000
    frames = bytes()
    for i in range(int(rate * 0.2)):
        sample = int(32767 * 0.3 * (i % 2))  # simple square-ish wave, valid PCM16
        frames += struct.pack("<h", sample)
    with wave.open(io, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(frames)
    return buf.getvalue()


def _create_with_wav(client, **overrides):
    """Create a generation requesting wav output so the TTS mock's wav bytes are decodable."""
    payload = {
        "prompt": "Write a 2-minute podcast intro about AI agents",
        "voice": "magnetic-voiced-male",
        "output_format": "wav",
        **overrides,
    }
    return client.post("/api/v1/generations", json=payload)


@pytest.fixture
def mocked_external():
    with respx.mock(base_url=STEP_BASE, assert_all_called=False) as router:
        _mock_stepfun(router)
        yield router


def test_health(client):
    c, _ = client
    r = c.get("/health")
    assert r.status_code == 200


def test_create_generation_returns_202(client, mocked_external):
    c, _ = client
    r = c.post(
        "/api/v1/generations",
        json={"prompt": "Write a 2-minute podcast intro about AI agents", "voice": "magnetic-voiced-male"},
    )
    assert r.status_code == 202
    body = r.json()
    assert body["status"] == "queued"


def test_full_pipeline_completes(client, mocked_external):
    c, session = client
    r = _create_with_wav(c)
    gen_id = r.json()["id"]

    # Eager mode runs the pipeline synchronously during .delay() — poll once
    r = c.get(f"/api/v1/generations/{gen_id}")
    body = r.json()
    assert body["status"] == "completed"
    assert body["audio_url"] is not None
    assert len(body["chunks"]) == 2
    # Chunks in order
    orders = [ch["order"] for ch in body["chunks"]]
    assert orders == sorted(orders)

    # Audio downloadable
    r = c.get(f"/api/v1/generations/{gen_id}/audio")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("audio/")
    assert len(r.content) > 0


def test_script_only_mode_skips_tts(client, mocked_external):
    c, _ = client
    r = _create_with_wav(c, prompt="Write a podcast about AI agents", mode="script")
    gen_id = r.json()["id"]
    r = c.get(f"/api/v1/generations/{gen_id}")
    body = r.json()
    assert body["status"] == "completed"
    assert body["audio_url"] is None
    assert len(body["chunks"]) > 0
    assert body["script_json"]["title"] == "AI Agents for Developers"


def test_search_trigger_runs_tavily(client, mocked_external):
    tavily_router = respx.mock(base_url="https://api.tavily.com")
    tavily_router.post("/search").mock(
        return_value=respx.MockResponse(
            200,
            json={
                "results": [
                    {
                        "title": "AI Agents Guide",
                        "url": "https://example.com/agents",
                        "content": "AI agents are autonomous software programs.",
                    }
                ]
            },
        )
    )
    with tavily_router:
        c, _ = client
        r = _create_with_wav(c, prompt="What are the latest trends in AI agents today?")
        gen_id = r.json()["id"]
        r = c.get(f"/api/v1/generations/{gen_id}")
        assert r.json()["status"] == "completed"


def test_list_generations(client, mocked_external):
    c, _ = client
    _create_with_wav(c, prompt="Write a podcast about AI agents")
    r = c.get("/api/v1/generations")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] >= 1


def test_voices_endpoint(client):
    c, _ = client
    r = c.get("/api/v1/voices")
    assert r.status_code == 200
    voices = r.json()
    # StepFun exposes twelve system voices for stepaudio-3-tts.
    assert len(voices) >= 12
    assert all("id" in v and "name" in v for v in voices)
