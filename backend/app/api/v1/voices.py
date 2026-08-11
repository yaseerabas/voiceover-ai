"""Voice catalog endpoints."""
import json
from pathlib import Path

from fastapi import APIRouter

from app.schemas.voice import VoiceRead

router = APIRouter(prefix="/voices", tags=["voices"])

_VOICES_FILE = Path(__file__).resolve().parents[2] / "data" / "voices.json"
_voices: list[VoiceRead] | None = None


def _load_voices() -> list[VoiceRead]:
    global _voices
    if _voices is None:
        with _VOICES_FILE.open(encoding="utf-8") as f:
            data = json.load(f)
        _voices = [VoiceRead(**v) for v in data["voices"]]
    return _voices


@router.get("", response_model=list[VoiceRead])
def list_voices() -> list[VoiceRead]:
    return _load_voices()
