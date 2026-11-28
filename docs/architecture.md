# VoiceOver AI — System Architecture

This document describes the runtime architecture of VoiceOver AI, an AI-powered
text-to-speech voice-over generation platform. Users submit a natural-language
prompt and receive a complete narrated voice-over: script → chunked → parallel
TTS synthesis → merged audio.

Companion documents:

- [SRS.md](SRS.md) — functional requirements and LLM output contracts
- [stack.md](stack.md) — technology decisions
- [../README.md](../README.md) — setup and run instructions

---

## 1. Overview

The system is split into two applications that communicate over REST:

- **Frontend** — Next.js 16 single-page app. Creates generations, polls status,
  and downloads audio.
- **Backend** — FastAPI API + Celery worker + PostgreSQL + Redis. Runs the
  generation pipeline asynchronously.

The API accepts a prompt, returns immediately (`202 Accepted`) with a generation
id, and a Celery worker drives the pipeline through ten discrete status stages.
The frontend polls the generation endpoint until it reaches a terminal state.

```
Browser
   │  REST (JSON)
   ▼
Next.js frontend  ───────────────►  FastAPI (API server)
                                        │  enqueue
                                        ▼
                                   Celery (Redis broker)
                                        │
                                        ▼
                          ┌─── Generation pipeline ───┐
                          │  intent → search → script │
                          │  → validate → chunk → TTS │
                          │  → merge                  │
                          └────────────┬──────────────┘
                                       ▼
                       PostgreSQL (history) + storage (R2/local)
```

---

## 2. High-Level Data Flow

```
Prompt (REST) → FastAPI → Celery → Intent → (Web Search) → Script LLM (StepFun)
             → Validator → Chunker → Parallel TTS (StepAudio 3) → Merger (pydub/ffmpeg)
             → Storage (R2/local) + Postgres history
```

Pipeline stages map to generation statuses, each with a progress percentage
(defined in `app/services/orchestrator.py`):

| Stage | Status | Progress |
|---|---|---|
| Enqueued | `queued` | 5% |
| Intent analysis | `analyzing` | 10% |
| Web search (conditional) | `searching` | 20% |
| Script generation | `scripting` | 35% |
| Validation | `validating` | 45% |
| Chunking | `chunking` | 55% |
| TTS synthesis (parallel) | `synthesizing` | 60% |
| Audio merge | `merging` | 95% |
| Done | `completed` | 100% |
| Failure | `failed` | — |

---

## 3. Frontend (Next.js 16 + TypeScript)

Location: `frontend/`

### 3.1 Responsibilities

- Prompt capture and generation settings form (voice, duration, language,
  creativity, research mode, output format, script-only mode).
- Live progress tracking via polling.
- Script preview, per-chunk status table, and audio download.
- Generation history list.

### 3.2 Structure

| Area | Role |
|---|---|
| `app/` | Next.js App Router pages (`/`, `/generations`, `/generations/[id]`) |
| `components/generations/` | Create form, detail view, history list, status badge |
| `components/ui/` | shadcn/ui primitives |
| `lib/api/` | Typed REST client (`client.ts`, `types.ts`) |
| `lib/hooks/` | TanStack Query hooks for generations and voices |
| `lib/store/` | Zustand store for "currently focused" generation |
| `lib/toast.ts` | Toast helper |

### 3.3 Data Management

- **TanStack Query** owns server state. `useGeneration(id)` polls every 2
  seconds while the generation is running and stops once it reaches
  `completed` or `failed`. List queries use `placeholderData` for smooth
  transitions. Mutations invalidate the `["generations"]` query keys.
- **Zustand** owns a single piece of UI state (`currentId`) so multiple
  components can react to which generation is in focus. It holds no server
  data.

### 3.4 Audio Download

- Local storage backend: the detail view renders a native `<audio>` element
  pointing at the API's audio URL and offers a download button.
- R2 backend: the API redirects to a presigned URL; the client downloads the
  blob directly.

---

## 4. Backend (FastAPI + Celery)

Location: `backend/`

### 4.1 Process Topology

Two processes share the `app/` package:

1. **API server** — `uvicorn app.main:app`. Handles CRUD, enqueues generation
   jobs, and serves/downloads audio. Uses the Redis URL only as a Celery
   client.
2. **Celery worker** — `celery -A app.workers.celery_app worker`. Runs the
   pipeline. Uses the Redis URL as broker and result backend.

### 4.2 Module Map

| Module | Responsibility |
|---|---|
| `app/main.py` | FastAPI application factory, CORS, `/health` |
| `app/core/config.py` | `Settings` (pydantic-settings), all env config |
| `app/core/logging.py` | Logging setup |
| `app/api/v1/` | Routers: `generations`, `voices` |
| `app/db/` | `base.py` (DeclarativeBase), `session.py` (engine/session factory) |
| `app/models/` | SQLAlchemy ORM: `Generation`, `Chunk`, `User`, `enums` |
| `app/schemas/` | Pydantic request/response models |
| `app/services/` | Pipeline steps + storage (see §6) |
| `app/workers/` | Celery app config and tasks |
| `app/prompts/` | System prompts and JSON schemas for the StepFun LLM calls |
| `app/data/voices.json` | Voice catalog served by the voices endpoint |

### 4.3 Celery Wiring

`app/workers/celery_app.py` creates the Celery app with Redis broker + result
backend. Notable configuration:

- `task_serializer`/`result_serializer`/`accept_content`: JSON only.
- `task_acks_late=True` and `worker_prefetch_multiplier=1`: tasks are
  re-delivered if a worker dies mid-chunk (at-least-once, combined with chunk
  retry counting).
- `task_always_eager` (env `CELERY_TASK_ALWAYS_EAGER`): runs tasks in-process,
  used by tests.
- **Windows**: the worker forces the `threads` pool (`worker_pool="threads"`)
  because billiard's prefork pool cannot spawn reliably on Windows. The
  pipeline is mostly I/O-bound (LLM, TTS, Redis), so threads are a safe
  fallback.

### 4.4 Celery Tasks

`app/workers/tasks.py` — a thin layer over the pipeline services:

- `run_generation(gen_id)` — entry point; invokes `run_pipeline` with a
  dispatch function.
- `synthesize_chunk(chunk_id)` — one TTS synthesis + storage upload per chunk.
  Bound task with `max_retries=3`, exponential backoff, and `acks_late`.
- `merge_and_finalize(gen_id)` — chord callback; merges completed chunk audio
  in order and finalizes the generation.
- `generation_failed(...)` — chord errback; marks the generation `failed` with
  the first chunk error.

Parallelism: chunk synthesis tasks run as a **Celery chord** — a `group` of
`synthesize_chunk` tasks whose callback (`merge_and_finalize`) fires only when
all chunks finish. The callback is chained with `link_error=[generation_failed]`
so any chunk failure marks the generation failed.

---

## 5. Data Model

Managed by SQLAlchemy 2 ORM and Alembic migrations (`backend/alembic/`).

### 5.1 `generations`

One row per user request. Key columns:

| Column | Purpose |
|---|---|
| `prompt` | Original user prompt |
| `voice_id`, `language`, `duration`, `creativity`, `research_mode` | Request settings |
| `output_format` | `mp3` \| `wav` \| `flac` \| `opus` \| `pcm` |
| `mode` | `audio` (full pipeline) \| `script` (no TTS) |
| `status` | One of the 10 pipeline statuses |
| `progress` | 0–100 percentage for UI polling |
| `error` | Failure message, when `failed` |
| `content_type`, `title`, `estimated_duration`, `script_json` | Script-stage results |
| `audio_key`, `audio_url` | Location of the merged final audio |
| `user_id` | Optional FK to `users` (auth deferred to Phase 2) |

### 5.2 `chunks`

One row per TTS synthesis unit, owned by a generation:

| Column | Purpose |
|---|---|
| `segment_index` | Script segment this chunk came from |
| `order` | Global ordering across all segments — merge order |
| `instruction` | Natural-language voice direction for StepAudio |
| `text` | Narration text to synthesize |
| `status` | `pending` → `processing` → `completed` \| `failed` |
| `retry_count`, `error` | Retry bookkeeping |
| `audio_key`, `duration_ms` | Stored result of the TTS call |

### 5.3 `users`

Exists only so the `generations.user_id` FK resolves; authentication is
explicitly deferred (Phase 2). No auth endpoints exist yet.

### 5.4 Relationships

- `generation.chunks` — ordered by `Chunk.order`, cascade delete.
- Chunks are created in `chunk_stage` and never mutated after synthesis except
  for status/audio fields (retry re-synthesizes in place).

---

## 6. Pipeline Services

All pipeline logic lives in `app/services/` as modular step functions, so the
pipeline runs identically under Celery, in eager mode, or in tests.

### 6.1 `orchestrator.py` — the pipeline

`run_pipeline(gen_id, dispatch_fn)` sequences the stages:

1. `analyze_stage` → `intent_service.analyze()`
2. `search_stage` (only if intent says research is required) →
   `search.search()` + `search.build_context()`
3. `script_stage` → `script_generator.generate()` (validated into
   `ScriptOutput`)
4. `chunk_stage` → `validator.clean_script()` then `chunker.chunk_segments()`,
   persisted as `Chunk` rows
5. Dispatch TTS — via `dispatch_fn` (Celery chord) or `_synthesize_eager`
   (tests / no-broker mode)
6. `merge_and_finalize` — merges completed chunks in `order`, stores final
   audio, marks `completed`

`script` mode (`_run_script_only`) skips TTS and merging entirely and stops at
`completed` with a script but no audio.

Any unhandled exception marks the generation `failed` with the message — the
pipeline never silently dies.

### 6.2 `intent.py`

Calls the StepFun intent model (`step-3.5-flash`) with `INTENT_SYSTEM_PROMPT`
and a JSON response format to decide `content_type`, `research_required`,
`language`, `duration`, `voice_style`, and a derived `search_query`.

- `research_mode` from the request is a hard override: if the user asked for
  research, search always runs.
- A keyword regex (`latest`, `today`, `research`, `statistics`, `current
  events`, …) also forces `research_required` (SRS §7).
- On any LLM failure it falls back to heuristic defaults rather than blocking
  the pipeline.

### 6.3 `search.py` (Tavily)

`search()` POSTs to the Tavily search API (`max_results` from settings,
`include_answer=true`). `build_context()` condenses results into a ≤4000-char
context block passed to the script LLM. Returns empty context if no API key is
configured (research mode is effectively a no-op in that case).

### 6.4 `script_generator.py`

Calls the StepFun script model (`step-3.7-flash`) with the user prompt, intent
fields, and optional search context. Enforces the SRS §19 contract via
`ScriptOutput`/`ScriptSegment` Pydantic models: title, language,
estimated_duration, and segments with speaker/instruction/text. Retries once on
parse/validation failure. Temperature is mapped from the user's `creativity`
setting (clamped to 0.2–1.0).

### 6.5 `validator.py`

Pure functions that clean and validate script segments before TTS:

- Strips markdown, URLs, HTML/XML/SSML tags, and unsupported symbols while
  preserving visible narration text (e.g. `**bold**` → `bold`).
- Normalizes whitespace; drops empty or over-long (≥1500 char) segments.
- Verifies balanced parentheses — StepAudio requires balanced inline `()`
  instructions.

### 6.6 `chunker.py`

Splits script segments into TTS-compatible chunks. StepAudio 3 has a 1,000
character per-request limit. Chunking is **never** a fixed character split:

- Budget = `max_chars − instruction length − safety_margin` (defaults 1000/50).
- Sentences accumulate into a chunk until the budget is exceeded.
- Over-budget single sentences split at clause boundaries (`:`, `;`, `,`, `—`).
- Hard character split only as an absolute last resort.
- Chunk `order` is global across all segments.

### 6.7 `tts.py`

One call to StepAudio 3 (`stepaudio-3-tts`) via the OpenAI-compatible
`/audio/speech` endpoint per chunk. Sends voice, the segment's global
`instruction` (max 500 chars), optional `language` code, and the text with its
inline `()` performance cues. Reads back the audio with pydub for a best-effort
duration measurement (failures are logged, not fatal). PCM output is decoded as
raw 16-bit audio at the configured sample rate.

### 6.8 `merger.py`

Concatenates chunk audio **by `chunk.order`, never by completion time**,
inserting configurable silence (`MERGE_SILENCE_MS`, default 350 ms) between
adjacent chunks. Exports to the requested output format (mp3 at 192 kbps).
Requires ffmpeg on PATH (pydub dependency).

### 6.9 `storage.py`

Abstract `StorageBackend` with two implementations:

- **LocalBackend** — filesystem under `local_audio_dir` for development and
  tests. Path-traversal guarded.
- **R2Backend** — Cloudflare R2 via boto3 (S3-compatible). Objects are uploaded
  with their proper `audio/*` content type; playback is proxied by the API.

Key layout: chunks at `audio/{generation_id}/{chunk_id}.{fmt}`, final merged
audio at `final/{generation_id}.{fmt}`. A module-level singleton caches the
selected backend (reset in tests).

---

## 7. API Surface

Base path `/api/v1` (CORS allows `http://localhost:3000` by default).

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | DB + Redis health probe |
| `POST` | `/generations` | Create a generation → `202` + id (enqueues Celery task) |
| `GET` | `/generations` | Paginated history (`offset`/`limit`, newest first) |
| `GET` | `/generations/{id}` | Generation detail incl. chunks |
| `GET` | `/generations/{id}/audio` | Stream merged audio for playback/download (proxied for local and R2) |
| `POST` | `/generations/{id}/retry` | Re-run a failed generation (only `failed` → `queued`) |
| `GET` | `/voices` | System voice catalog; `?include_cloned=true` also lists cloned voices |

Notable behaviors:

- `create_generation` responds immediately; all long work happens in Celery.
- `get_generation_audio` returns `409` if audio is not ready, `404` if missing.
- `retry` re-enqueues the whole generation; the pipeline re-runs from intent
  and re-synthesizes chunks (failed chunks carry `retry_count`).

---

## 8. Configuration

All settings are environment variables, documented in
`backend/.env.example` and defined in `app/core/config.py`. Highlights:

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./data/dev.db` | PostgreSQL for prod; SQLite for dev |
| `REDIS_URL` | `redis://localhost:6379/0` | Celery broker + result backend |
| `STEP_API_KEY` / `STEP_BASE_URL` | — / `https://api.stepfun.ai/v1` | StepFun (LLM + TTS) |
| `STEP_LLM_MODEL` / `STEP_INTENT_MODEL` / `STEP_TTS_MODEL` | `step-3.7-flash` / `step-3.5-flash` / `stepaudio-3-tts` | Model selection |
| `TAVILY_API_KEY` | — | Research mode only |
| `STORAGE_BACKEND` | `local` | `local` or `r2` (+ R2 endpoint/keys/bucket) |
| `TTS_MAX_CHARS` / `TTS_SAFETY_MARGIN` | `1000` / `50` | Chunker budget |
| `MERGE_SILENCE_MS` | `350` | Silence between chunks |
| `CHUNK_MAX_RETRIES` | `3` | TTS chunk retry count |
| `CELERY_TASK_ALWAYS_EAGER` | `false` | In-process execution (tests) |
| `CORS_ORIGINS` | `["http://localhost:3000"]` | Allowed frontend origins |

---

## 9. Reliability & Error Handling

- **Retries**: chunk synthesis uses Celery autoretry (max 3, exponential
  backoff capped at 60 s) with `acks_late` so a crashed worker re-delivers the
  chunk. Retry count is persisted on the chunk.
- **Chord semantics**: the merge callback runs only after all chunk tasks
  succeed; a failing chunk fires the errback and marks the generation `failed`
  rather than merging a partial result. `merge_and_finalize` also verifies
  every chunk completed before merging.
- **LLM resilience**: intent analysis falls back to heuristics; script
  generation retries once; both use `response_format=json_object` and strict
  Pydantic validation.
- **Order preservation**: chunks always merge by `Chunk.order`, and ordering is
  set at chunk creation time, independent of synthesis completion order.
- **Path safety**: LocalBackend resolves keys and rejects path traversal.
- **Failure surfacing**: generation `error` + `progress` are stored and shown
  in the UI; the frontend offers a retry action for `failed` generations.

---

## 10. Testing Strategy

Location: `backend/tests/`

- **Unit tests** (`unit/`): chunker, validator, merger — pure, offline, no
  network or API keys (merger tests generate tones with pydub's `Sine`).
- **Integration tests** (`integration/`): full API flow against an in-memory
  SQLite DB with StepFun and Tavily mocked via `respx`. `CELERY_TASK_ALWAYS_EAGER`
  runs the pipeline in-process, so no broker is needed. The TTS mock returns a
  small real WAV so the merger can decode it.
- **Fixtures** (`conftest.py`): temp SQLite + temp local storage + mocked
  external HTTP, with the orchestrator's `SessionLocal` swapped to the test
  session.

Frontend validation: `npm run lint` and `npm run build` (no unit test runner
configured yet).

---

## 11. Deployment / Run Model

See the README for exact commands. The production shape is:

- **API**: `uvicorn app.main:app` (multiple replicas behind a load balancer —
  the API is stateless except for DB/Redis connections).
- **Worker**: one or more `celery -A app.workers.celery_app worker` processes
  (`--concurrency=4`), which is where TTS parallelism happens. On Windows the
  pool is forced to threads.
- **Services**: managed PostgreSQL (history), Redis (broker/backend), storage
  (R2 or local), and ffmpeg available to workers for merging.
- **Frontend**: `next build` + `next start`, configured with
  `NEXT_PUBLIC_API_BASE_URL`.

Scaling notes:

- API and worker scale independently.
- TTS fan-out is bounded by worker concurrency; a chord dispatches one task per
  chunk.
- Long-form content is handled by chunking rather than streaming; StepAudio
  streaming is a documented future enhancement (SRS §15).

---

## 12. Known Limitations / Future Work

- **Auth**: `users` table exists but no auth flows; all generations are
  anonymous (Phase 2).
- **Streaming**: StepAudio WebSocket streaming for early playback is not
  implemented (SRS §15).
- **Pagination**: the history list API supports it, but the UI shows only the
  first page ("pagination coming in a later phase").
- **Multi-speaker / voice cloning / music / subtitles**: documented
  extensibility targets in SRS §18.
