"""Generation endpoints."""
import logging
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.api.deps import DbSession
from app.models import Generation, GenerationStatus
from app.schemas.generation import (
    CreateGeneration,
    GenerationCreated,
    GenerationList,
    GenerationRead,
)
from app.workers.tasks import run_generation

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/generations", tags=["generations"])


@router.post("", status_code=202, response_model=GenerationCreated)
def create_generation(payload: CreateGeneration, db: DbSession) -> GenerationCreated:
    """Kick off a new generation. Returns immediately; status via polling."""
    gen = Generation(
        prompt=payload.prompt,
        language=payload.language,
        duration=payload.duration,
        voice_id=payload.voice,
        creativity=payload.creativity,
        research_mode=payload.research_mode,
        output_format=payload.output_format,
        mode=payload.mode,
        status=GenerationStatus.queued,
        progress=5,
    )
    db.add(gen)
    db.commit()
    db.refresh(gen)
    run_generation.delay(str(gen.id))
    return GenerationCreated(id=gen.id, status=gen.status, progress=gen.progress)


@router.get("", response_model=GenerationList)
def list_generations(
    db: DbSession,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
) -> GenerationList:
    total = db.scalar(select(func.count()).select_from(Generation)) or 0
    rows = db.scalars(
        select(Generation)
        .options(selectinload(Generation.chunks))
        .order_by(Generation.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return GenerationList(
        items=[GenerationRead.model_validate(g) for g in rows],
        total=total,
    )


@router.get("/{generation_id}", response_model=GenerationRead)
def get_generation(generation_id: UUID, db: DbSession) -> Generation:
    gen = db.scalar(
        select(Generation)
        .where(Generation.id == generation_id)
        .options(selectinload(Generation.chunks))
    )
    if gen is None:
        raise HTTPException(status_code=404, detail="generation not found")
    return gen


@router.get("/{generation_id}/audio")
def get_generation_audio(generation_id: UUID, db: DbSession) -> Response:
    """Serve the merged audio for playback and download.

    Audio is proxied through the API for every storage backend. This keeps the
    URL stable (R2 presigned URLs expire), avoids CORS issues for the browser's
    <audio> element, and guarantees a correct audio/* content type.
    """
    gen = db.get(Generation, generation_id)
    if gen is None:
        raise HTTPException(status_code=404, detail="generation not found")
    if gen.status != GenerationStatus.completed or not gen.audio_key:
        raise HTTPException(status_code=409, detail="audio not ready yet")

    from app.services.storage import get_storage, media_type_for

    try:
        audio = get_storage().read(gen.audio_key)
    except Exception as exc:  # noqa: BLE001 — missing object or storage outage
        logger.warning("could not read audio for generation %s: %s", generation_id, exc)
        raise HTTPException(status_code=404, detail="audio file missing") from exc

    filename = f"voiceover-{generation_id}.{gen.output_format.value}"
    return Response(
        content=audio,
        media_type=media_type_for(gen.audio_key),
        headers={
            "Content-Disposition": f'inline; filename="{filename}"',
            "Cache-Control": "private, max-age=300",
        },
    )


@router.post("/{generation_id}/retry", response_model=GenerationRead)
def retry_generation(generation_id: UUID, db: DbSession) -> Generation:
    """Re-run the pipeline for a failed generation, retrying only failed chunks."""
    gen = db.scalar(
        select(Generation).where(Generation.id == generation_id).options(selectinload(Generation.chunks))
    )
    if gen is None:
        raise HTTPException(status_code=404, detail="generation not found")
    if gen.status != GenerationStatus.failed:
        raise HTTPException(status_code=409, detail="only failed generations can be retried")

    gen.status = GenerationStatus.queued
    gen.progress = 5
    gen.error = None
    db.commit()
    run_generation.delay(str(gen.id))
    return gen
