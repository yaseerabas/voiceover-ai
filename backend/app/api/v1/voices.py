"""Voice catalog endpoints.

System voices come from the bundled catalog (which mirrors
``GET /v1/audio/system_voices`` for the TTS model). Cloned voices are fetched
from ``GET /v1/audio/voices`` on demand and cached briefly so the selector also
shows voices cloned in the StepFun console.

Docs:
- https://platform.stepfun.ai/docs/en/api-reference/audio/system-voices
- https://platform.stepfun.ai/docs/en/api-reference/audio/list-voice
"""
import json
import logging
import time
from pathlib import Path

import httpx
from fastapi import APIRouter

from app.core.config import get_settings
from app.schemas.voice import VoiceRead

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/voices", tags=["voices"])

_VOICES_FILE = Path(__file__).resolve().parents[2] / "data" / "voices.json"
_voices: list[VoiceRead] | None = None

_CLONED_TTL_SECONDS = 300
_cloned_cache: tuple[float, list[VoiceRead]] = (0.0, [])


def _load_voices() -> list[VoiceRead]:
    global _voices
    if _voices is None:
        with _VOICES_FILE.open(encoding="utf-8") as f:
            data = json.load(f)
        _voices = [VoiceRead(**v) for v in data["voices"]]
    return _voices


def _fetch_cloned_voices() -> list[VoiceRead]:
    """List the account's cloned voices, falling back to stale cache on errors."""
    global _cloned_cache

    settings = get_settings()
    if not settings.step_api_key:
        return []

    now = time.monotonic()
    cached_at, cached = _cloned_cache
    if cached and now - cached_at < _CLONED_TTL_SECONDS:
        return cached

    try:
        with httpx.Client(timeout=5.0) as client:
            response = client.get(
                f"{settings.step_base_url.rstrip('/')}/audio/voices",
                params={"limit": 100, "order": "desc"},
                headers={"Authorization": f"Bearer {settings.step_api_key}"},
            )
            response.raise_for_status()
            payload = response.json()
    except Exception as exc:  # noqa: BLE001 — a voice-list outage must not break the app
        logger.warning("could not list cloned StepFun voices: %s", exc)
        return cached

    voices = [
        VoiceRead(
            id=item["id"],
            name=f"Cloned voice · {item['id']}",
            gender="unknown",
            use_cases=["cloned voice"],
        )
        for item in payload.get("data", [])
        if item.get("id")
    ]
    _cloned_cache = (now, voices)
    return voices


@router.get("", response_model=list[VoiceRead])
def list_voices(include_cloned: bool = False) -> list[VoiceRead]:
    system = _load_voices()
    if not include_cloned:
        return system
    known = {voice.id for voice in system}
    return system + [voice for voice in _fetch_cloned_voices() if voice.id not in known]
