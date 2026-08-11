"""Generation model — one row per user generation request."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Enum, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import GenerationMode, GenerationStatus, OutputFormat

JSONVariant = JSON().with_variant(JSON, "postgresql")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Generation(Base):
    __tablename__ = "generations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    prompt: Mapped[str] = mapped_column(Text, nullable=False)

    content_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    language: Mapped[str | None] = mapped_column(String(32), nullable=True)
    duration: Mapped[str | None] = mapped_column(String(32), nullable=True)
    voice_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    creativity: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    research_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    output_format: Mapped[OutputFormat] = mapped_column(
        Enum(OutputFormat, name="output_format"), default=OutputFormat.mp3, nullable=False
    )
    mode: Mapped[GenerationMode] = mapped_column(
        Enum(GenerationMode, name="generation_mode"), default=GenerationMode.audio, nullable=False
    )

    status: Mapped[GenerationStatus] = mapped_column(
        Enum(GenerationStatus, name="generation_status"),
        default=GenerationStatus.queued,
        nullable=False,
    )
    progress: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    title: Mapped[str | None] = mapped_column(String(256), nullable=True)
    estimated_duration: Mapped[int | None] = mapped_column(Integer, nullable=True)
    script_json: Mapped[dict | None] = mapped_column(JSONVariant, nullable=True)

    audio_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    audio_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    chunks: Mapped[list["Chunk"]] = relationship(
        back_populates="generation", cascade="all, delete-orphan", order_by="Chunk.order"
    )
