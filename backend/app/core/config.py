"""Application settings loaded from environment variables (.env)."""
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")

    # --- Database / Redis ---
    database_url: str = "sqlite:///./data/dev.db"
    redis_url: str = "redis://localhost:6379/0"

    # --- StepFun (LLM + TTS) ---
    step_api_key: str = ""
    step_base_url: str = "https://api.stepfun.ai/v1"
    step_llm_model: str = "step-3.7-flash"
    step_intent_model: str = "step-3.5-flash"
    step_tts_model: str = "stepaudio-3-tts"
    # StepAudio 3 allows up to 500 chars of global delivery guidance
    # (StepAudio 2.5 was capped at 200).
    step_tts_instruction_max_chars: int = 500
    # StepAudio defaults; exposed so a single generation can be tuned later.
    step_tts_sample_rate: int = 24000

    # --- Tavily search ---
    tavily_api_key: str = ""
    search_result_limit: int = 5

    # --- Storage ---
    storage_backend: str = "local"  # "local" | "r2"
    local_audio_dir: str = "./data/audio"
    r2_endpoint_url: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_bucket: str = "voiceover-ai"
    r2_region: str = "auto"

    # --- Pipeline tuning ---
    tts_max_chars: int = 1000
    tts_safety_margin: int = 50
    merge_silence_ms: int = 350
    chunk_max_retries: int = 3

    # --- Celery ---
    celery_worker_concurrency: int = 4
    celery_task_always_eager: bool = False

    # --- CORS ---
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])


@lru_cache
def get_settings() -> Settings:
    return Settings()
