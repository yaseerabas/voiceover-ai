"""Pipeline orchestrator — step functions shared by the Celery task and tests.

The Celery task is a thin wrapper; running the pipeline in-process (eager mode
or directly) lets tests exercise the whole flow without a broker.
"""
import json
import logging
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Chunk, Generation, GenerationMode, GenerationStatus
from app.models.enums import ChunkStatus, OutputFormat
from app.schemas.script import ScriptOutput
from app.services import chunker, intent as intent_service
from app.services import merger, script_generator, search, tts, validator

logger = logging.getLogger(__name__)

# stage → progress % (SRS pipeline order)
STAGE_PROGRESS = {
    GenerationStatus.queued: 5,
    GenerationStatus.analyzing: 10,
    GenerationStatus.searching: 20,
    GenerationStatus.scripting: 35,
    GenerationStatus.validating: 45,
    GenerationStatus.chunking: 55,
    GenerationStatus.synthesizing: 60,
    GenerationStatus.merging: 95,
    GenerationStatus.completed: 100,
}


def set_status(db: Session, gen: Generation, status: GenerationStatus, progress: int | None = None) -> None:
    gen.status = status
    gen.progress = progress if progress is not None else STAGE_PROGRESS.get(status, gen.progress)
    db.commit()


def analyze_stage(db: Session, gen: Generation) -> "intent_service.Intent":
    intent = intent_service.analyze(gen.prompt, research_mode=gen.research_mode)
    gen.content_type = intent.content_type
    gen.language = intent.language
    gen.duration = intent.duration
    db.commit()
    return intent


def search_stage(db: Session, gen: Generation, intent: "intent_service.Intent") -> str:
    query = intent.search_query or gen.prompt
    results = search.search(query)
    return search.build_context(results)


def script_stage(
    db: Session,
    gen: Generation,
    intent: "intent_service.Intent",
    search_context: str = "",
) -> ScriptOutput:
    script = script_generator.generate(
        gen.prompt,
        intent,
        search_context=search_context,
        creativity=gen.creativity,
    )
    gen.title = script.title
    gen.language = script.language
    gen.estimated_duration = script.estimated_duration
    gen.script_json = script.model_dump()
    db.commit()
    return script


def chunk_stage(db: Session, gen: Generation, script: ScriptOutput) -> list[Chunk]:
    settings = get_settings()
    cleaned = validator.clean_script(script.segments)
    chunks = chunker.chunk_segments(
        cleaned,
        max_chars=settings.tts_max_chars,
        safety_margin=settings.tts_safety_margin,
    )
    rows = [
        Chunk(
            generation_id=gen.id,
            segment_index=c.segment_index,
            order=c.order,
            instruction=c.instruction,
            text=c.text,
            status=ChunkStatus.pending,
        )
        for c in chunks
    ]
    db.add_all(rows)
    db.commit()
    for row in rows:
        db.refresh(row)
    return rows


def fail_generation(db: Session, gen: Generation, message: str) -> None:
    gen.status = GenerationStatus.failed
    gen.error = message
    db.commit()


def run_pipeline(gen_id: str, dispatch_fn=None) -> None:
    """Run the full pipeline for a generation.

    `dispatch_fn(chunk_ids, gen_id)` is called once chunks are ready and is
    responsible for the parallel TTS + merge. The Celery worker passes a function
    that builds a chord; tests pass an eager implementation.
    """
    settings = get_settings()
    from app.db.session import SessionLocal

    # Celery passes ids as strings; the Uuid column needs a real UUID object.
    try:
        gen_id_uuid = uuid.UUID(gen_id)
    except (ValueError, AttributeError, TypeError):
        gen_id_uuid = gen_id

    db = SessionLocal()
    try:
        gen = db.get(Generation, gen_id_uuid)
        if gen is None:
            return
        if gen.mode == GenerationMode.script:
            _run_script_only(db, gen)
            return

        set_status(db, gen, GenerationStatus.analyzing)
        intent = analyze_stage(db, gen)

        search_context = ""
        if intent.research_required:
            set_status(db, gen, GenerationStatus.searching)
            search_context = search_stage(db, gen, intent)

        set_status(db, gen, GenerationStatus.scripting)
        script = script_stage(db, gen, intent, search_context)

        set_status(db, gen, GenerationStatus.validating)
        set_status(db, gen, GenerationStatus.chunking)
        chunks = chunk_stage(db, gen, script)

        set_status(db, gen, GenerationStatus.synthesizing)
        if dispatch_fn is None:
            _synthesize_eager(db, gen, chunks)
        else:
            dispatch_fn([str(c.id) for c in chunks], str(gen.id))

        # dispatch_fn is responsible for merging + finalizing in the async path.
        if dispatch_fn is None:
            merge_and_finalize(gen_id)
    except Exception as exc:  # noqa: BLE001 — pipeline must never silently die
        logger.exception("pipeline failed for generation %s", gen_id)
        gen = db.get(Generation, gen_id_uuid)
        if gen is not None:
            fail_generation(db, gen, str(exc))
    finally:
        db.close()


def _run_script_only(db: Session, gen: Generation) -> None:
    """Script-only mode: no TTS. Runs intent → search → script → validate → store."""
    set_status(db, gen, GenerationStatus.analyzing)
    intent = analyze_stage(db, gen)
    search_context = ""
    if intent.research_required:
        set_status(db, gen, GenerationStatus.searching)
        search_context = search_stage(db, gen, intent)
    set_status(db, gen, GenerationStatus.scripting)
    script = script_stage(db, gen, intent, search_context)
    set_status(db, gen, GenerationStatus.validating)
    set_status(db, gen, GenerationStatus.chunking)
    chunk_stage(db, gen, script)
    set_status(db, gen, GenerationStatus.completed)


def _synthesize_eager(db: Session, gen: Generation, chunks: list[Chunk]) -> None:
    """Synchronous synthesis used when no Celery dispatch is available (tests)."""
    settings = get_settings()
    from app.services.storage import chunk_key, get_storage

    storage = get_storage()
    for chunk in chunks:
        chunk.status = ChunkStatus.processing
        db.commit()
        try:
            result = tts.synthesize(
                voice=gen.voice_id or "magnetic-voiced-male",
                instruction=chunk.instruction,
                text=chunk.text,
                response_format=gen.output_format.value,
                language=gen.language,
            )
            key = chunk_key(str(gen.id), str(chunk.id), result.format)
            storage.save(key, result.audio)
            chunk.status = ChunkStatus.completed
            chunk.audio_key = key
            chunk.duration_ms = result.duration_ms
        except Exception as exc:  # noqa: BLE001
            chunk.status = ChunkStatus.failed
            chunk.error = str(exc)
            chunk.retry_count += 1
            raise
        db.commit()


def merge_and_finalize(gen_id: str) -> None:
    """Merge completed chunk audio in order and store the final file."""
    settings = get_settings()
    from app.db.session import SessionLocal
    from app.services.storage import final_key, get_storage

    try:
        gen_id_uuid = uuid.UUID(gen_id)
    except (ValueError, AttributeError, TypeError):
        gen_id_uuid = gen_id

    db = SessionLocal()
    try:
        gen = db.get(Generation, gen_id_uuid)
        if gen is None:
            return
        set_status(db, gen, GenerationStatus.merging)
        chunks = list(db.scalars(select(Chunk).where(Chunk.generation_id == gen_id_uuid).order_by(Chunk.order)))
        items = [
            (c.order, get_storage().read(c.audio_key), gen.output_format.value)
            for c in chunks
            if c.status == ChunkStatus.completed and c.audio_key
        ]
        if len(items) != len(chunks):
            raise RuntimeError(
                f"not all chunks synthesized ({len(items)}/{len(chunks)})"
            )
        audio_bytes, duration_ms = merger.merge_audio(
            items, output_format=gen.output_format.value, silence_ms=settings.merge_silence_ms
        )
        key = final_key(str(gen.id), gen.output_format.value)
        get_storage().save(key, audio_bytes)
        gen.audio_key = key
        # Stable, non-expiring playback URL. R2 presigned URLs expire after an
        # hour, so they must never be persisted here.
        gen.audio_url = f"/api/v1/generations/{gen.id}/audio"
        gen.estimated_duration = int(duration_ms / 1000)
        set_status(db, gen, GenerationStatus.completed)
    except Exception as exc:  # noqa: BLE001
        logger.exception("merge failed for generation %s", gen_id)
        gen = db.get(Generation, gen_id_uuid)
        if gen is not None:
            fail_generation(db, gen, str(exc))
    finally:
        db.close()
