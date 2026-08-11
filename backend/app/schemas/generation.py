"""API schemas for generation lifecycle."""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.enums import ChunkStatus, GenerationMode, GenerationStatus, OutputFormat


class CreateGeneration(BaseModel):
    prompt: str = Field(min_length=3, max_length=10000)
    language: str | None = None
    duration: str | None = None
    voice: str | None = None
    creativity: float = Field(default=0.5, ge=0.0, le=1.0)
    research_mode: bool = False
    output_format: OutputFormat = OutputFormat.mp3
    mode: GenerationMode = GenerationMode.audio


class ChunkRead(BaseModel):
    id: UUID
    order: int
    instruction: str
    text: str
    status: ChunkStatus
    duration_ms: float | None

    model_config = {"from_attributes": True}


class GenerationRead(BaseModel):
    id: UUID
    prompt: str
    content_type: str | None
    language: str | None
    duration: str | None
    voice_id: str | None
    creativity: float
    research_mode: bool
    output_format: OutputFormat
    mode: GenerationMode
    status: GenerationStatus
    progress: int
    error: str | None
    title: str | None
    estimated_duration: int | None
    script_json: dict | None
    audio_url: str | None
    created_at: datetime
    updated_at: datetime
    chunks: list[ChunkRead] = []

    model_config = {"from_attributes": True}


class GenerationCreated(BaseModel):
    id: UUID
    status: GenerationStatus
    progress: int


class GenerationList(BaseModel):
    items: list[GenerationRead]
    total: int
