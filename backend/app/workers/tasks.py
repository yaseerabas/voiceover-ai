"""Celery tasks — the async generation pipeline.

Flow: run_generation → (chunks ready) → group(synthesize_chunk) + chord(merge_and_finalize)
"""
import logging
import uuid

from celery import chord, group
from sqlalchemy import select

from app.core.config import get_settings
from app.models import Chunk, Generation, GenerationMode, GenerationStatus
from app.models.enums import ChunkStatus
from app.services.orchestrator import run_pipeline
from app.services.storage import chunk_key
from app.services import tts as tts_service
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def _to_uuid(value: str) -> uuid.UUID | str:
    try:
        return uuid.UUID(value)
    except (ValueError, AttributeError, TypeError):
        return value


def _dispatch_chord(chunk_ids: list[str], gen_id: str) -> None:
    """Dispatch parallel TTS tasks + a merge callback that runs when all finish.

    ``link_error`` is attached to the chord BODY (the merge callback), not the
    header group — Celery raises ``ChordError`` in the body when any header task
    fails, which then fires the errback.
    """
    tasks = group(synthesize_chunk.s(cid) for cid in chunk_ids)
    callback = merge_and_finalize.s(gen_id).set(
        link_error=[generation_failed.s(gen_id)]
    )
    chord(tasks)(callback)

@celery_app.task(bind=True, max_retries=3, retry_backoff=True, retry_backoff_max=60, acks_late=True)
def synthesize_chunk(self, chunk_id: str) -> str:
    """Synthesize one chunk of speech, upload to storage. Autoretry on failure."""
    settings = get_settings()
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        chunk = db.get(Chunk, _to_uuid(chunk_id))
        if chunk is None:
            return ""
        gen = db.get(Generation, chunk.generation_id)
        if gen is None:
            return ""

        chunk.status = ChunkStatus.processing
        chunk.error = None
        db.commit()

        try:
            result = tts_service.synthesize(
                voice=gen.voice_id or "magnetic-voiced-male",
                instruction=chunk.instruction,
                text=chunk.text,
                response_format=gen.output_format.value,
                language=gen.language,
            )
        except Exception as exc:
            chunk.retry_count += 1
            chunk.error = str(exc)
            db.commit()
            raise self.retry(exc=exc, countdown=min(2 ** self.request.retries * 5, 60)) from exc

        key = chunk_key(str(gen.id), chunk_id, result.format)
        from app.services.storage import get_storage

        get_storage().save(key, result.audio)
        chunk.status = ChunkStatus.completed
        chunk.audio_key = key
        chunk.duration_ms = result.duration_ms
        chunk.retry_count = 0
        db.commit()
        return key
    except Exception as exc:  # noqa: BLE001
        logger.exception("chunk %s failed permanently", chunk_id)
        raise exc
    finally:
        db.close()


@celery_app.task
def merge_and_finalize(results: list, gen_id: str) -> None:
    """Merge all completed chunk audio in order and finalize the generation.

    Celery chord callbacks receive the group results as the FIRST positional
    argument; the chained .s(gen_id) value arrives second.
    """
    from app.services.orchestrator import merge_and_finalize as _merge

    _merge(gen_id)


@celery_app.task
def run_generation(gen_id: str) -> None:
    """Entry task — orchestrates the full pipeline and dispatches the TTS chord."""
    run_pipeline(gen_id, dispatch_fn=_dispatch_chord)


@celery_app.task
def generation_failed(request, exc, traceback):
    """Chord errback — mark the generation failed with the first chunk error.

    Celery invokes new-style errbacks (arity > 1) as ``(request, exc, traceback)``.
    The ``request`` is a fake Context built from the chord body's signature, so
    the generation id is recoverable from ``request.args`` (we chain the body via
    ``merge_and_finalize.s(gen_id)``).
    """
    from app.db.session import SessionLocal

    gen_id = None
    if getattr(request, "args", None):
        gen_id = request.args[0]
    if not gen_id:
        gen_id = request.kwargs.get("gen_id", "")

    db = SessionLocal()
    try:
        gen = db.get(Generation, _to_uuid(gen_id))
        if gen is not None:
            gen.status = GenerationStatus.failed
            gen.error = f"TTS synthesis failed: {exc}"
            db.commit()
    finally:
        db.close()
