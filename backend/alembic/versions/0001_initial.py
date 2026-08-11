"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-08-05
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy import Enum

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=256), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_table(
        "generations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("content_type", sa.String(length=64), nullable=True),
        sa.Column("language", sa.String(length=32), nullable=True),
        sa.Column("duration", sa.String(length=32), nullable=True),
        sa.Column("voice_id", sa.String(length=64), nullable=True),
        sa.Column("creativity", sa.Float(), nullable=False),
        sa.Column("research_mode", sa.Boolean(), nullable=False),
        sa.Column(
            "output_format",
            Enum("mp3", "wav", "flac", "opus", "pcm", name="output_format"),
            nullable=False,
        ),
        sa.Column(
            "mode",
            Enum("audio", "script", name="generation_mode"),
            nullable=False,
        ),
        sa.Column(
            "status",
            Enum(
                "queued",
                "analyzing",
                "searching",
                "scripting",
                "validating",
                "chunking",
                "synthesizing",
                "merging",
                "completed",
                "failed",
                name="generation_status",
            ),
            nullable=False,
        ),
        sa.Column("progress", sa.Integer(), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("title", sa.String(length=256), nullable=True),
        sa.Column("estimated_duration", sa.Integer(), nullable=True),
        sa.Column("script_json", sa.JSON(), nullable=True),
        sa.Column("audio_key", sa.String(length=512), nullable=True),
        sa.Column("audio_url", sa.String(length=1024), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "chunks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("generation_id", sa.Uuid(), nullable=False),
        sa.Column("segment_index", sa.Integer(), nullable=False),
        sa.Column("order", sa.Integer(), nullable=False),
        sa.Column("instruction", sa.Text(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column(
            "status",
            Enum("pending", "processing", "completed", "failed", name="chunk_status"),
            nullable=False,
        ),
        sa.Column("retry_count", sa.Integer(), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("audio_key", sa.String(length=512), nullable=True),
        sa.Column("duration_ms", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.ForeignKeyConstraint(["generation_id"], ["generations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_chunks_generation_id"), "chunks", ["generation_id"], unique=False)
    op.create_index(op.f("ix_chunks_order"), "chunks", ["order"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_chunks_order"), table_name="chunks")
    op.drop_index(op.f("ix_chunks_generation_id"), table_name="chunks")
    op.drop_table("chunks")
    op.drop_table("generations")
    op.drop_table("users")
    for name in ("output_format", "generation_mode", "generation_status", "chunk_status"):
        op.execute(sa.text(f"DROP TYPE IF EXISTS {name}"))
