# Changelog

All notable changes to the VoiceOver AI project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `docs/architecture.md` — full system architecture documentation (pipeline,
  data model, API surface, deployment model).

### Changed

- **StepAudio 3 TTS** — upgraded the synthesis model from `stepaudio-2.5-tts`
  to `stepaudio-3-tts`; global delivery instructions now allow up to 500
  characters.
- **Expressive scripts** — the script writer prompt now embeds the
  `stepaudio-3-tts-scripting` skill, so segments include a persona/tone
  instruction plus purposeful inline `()` performance cues.
- **Language-aware synthesis** — the generation language is mapped to a
  StepAudio language code (`en`, `zh`, `ja`, `ko`, `fr`, `es`) instead of
  always defaulting to English.
- **Playable audio** — `/generations/{id}/audio` proxies audio for both local
  and R2 storage with a real `audio/*` content type, and the detail page plays
  the downloaded blob instead of relying on an expiring URL. R2 uploads now set
  `ContentType`.
- **Cloned voices** — `GET /voices?include_cloned=true` merges the account's
  cloned voices from `/v1/audio/voices` into the catalog.
- **History cards** — fixed text overflow by applying card padding and proper
  truncation/min-width handling.
- **PCM output** — raw PCM chunks are decoded and exported correctly.

### Fixed

- Persisted `audio_url` no longer stores an expiring R2 presigned URL.

## [0.1.0] - 2026-08-11

### Added

- **Generation pipeline** — end-to-end voice-over generation:
  intent analysis → optional web search → script generation → validation →
  chunking → parallel TTS synthesis → audio merge.
- **Intent analysis** — StepFun LLM classifies content type, language,
  duration, and whether research is required; keyword triggers and a request
  `research_mode` flag force web search (SRS §7).
- **Web search** — optional Tavily integration that feeds condensed search
  context into the script LLM.
- **Script generation** — StepFun LLM produces structured JSON scripts
  (title, segments with speaker/instruction/text) validated against Pydantic
  models; one retry on parse/validation failure.
- **Script validation** — strips markdown, URLs, HTML/XML/SSML tags, and
  unsupported symbols while preserving narration text; verifies balanced
  inline `()` instructions.
- **Script chunking** — sentence-aware chunker respecting the StepAudio 2.5
  ~1000-character limit, with clause-boundary splitting and a safety margin.
- **TTS synthesis** — parallel StepAudio 2.5 synthesis per chunk via Celery
  chords, with retries (max 3, exponential backoff) and `acks_late`.
- **Audio merging** — pydub/ffmpeg merger that concatenates chunks by order
  (never completion time) with configurable inter-chunk silence.
- **Storage backends** — local filesystem (dev/tests) and Cloudflare R2
  (S3-compatible) with presigned URL downloads.
- **REST API** (`/api/v1`) — create, list, and fetch generations; download
  merged audio; retry failed generations; voice catalog endpoint.
- **Script-only mode** — generate the narration script without TTS.
- **Frontend** — Next.js 16 + TypeScript app (shadcn/ui, TanStack Query,
  Zustand): generation form, live progress polling, script/chunk detail view,
  audio download, and history list.
- **Data model** — PostgreSQL-ready SQLAlchemy 2 models (`generations`,
  `chunks`, `users`) with Alembic migrations.
- **Configuration** — environment-driven settings (`pydantic-settings`) for
  database, Redis, StepFun, Tavily, storage, and pipeline tuning.
- **Tests** — unit tests for chunker/validator/merger and integration tests
  covering the full API flow with StepFun/Tavily mocked via `respx`.

### Notes

- Authentication is deferred (Phase 2); the `users` table exists so the
  `generations.user_id` foreign key resolves.
- Celery workers fall back to the `threads` pool on Windows where the prefork
  pool cannot spawn reliably.
