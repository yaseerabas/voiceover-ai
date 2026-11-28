"""Pydantic schemas for script generation output (§19 contract)."""
from pydantic import BaseModel, Field


class ScriptSegment(BaseModel):
    id: int
    speaker: str
    instruction: str = Field(default="", max_length=500)
    text: str
    pause_duration: int | None = Field(default=None, ge=0)
    estimated_characters: int | None = None


class ScriptOutput(BaseModel):
    title: str
    language: str
    estimated_duration: int = Field(ge=0)
    segments: list[ScriptSegment]
