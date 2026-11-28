# VoiceOver AI

AI-powered text-to-speech (voice-over) generation platform. Users provide a natural-language prompt and the platform generates a complete, narrated voice-over: script → chunked → parallel TTS synthesis → merged audio.

See [SRS.md](SRS.md) for the full specification and [stack.md](stack.md) for the technology stack.

## Architecture

```
Prompt (REST) → FastAPI → Celery → Intent → (Web Search) → Script LLM (StepFun)
             → Validator → Chunker → Parallel TTS (StepAudio 3) → Merger (pydub/ffmpeg)
             → Storage (R2/local) + Postgres history
```

- **Frontend:** Next.js 16 + TypeScript (TanStack Query + Zustand)
- **Backend:** FastAPI + Celery + Redis + PostgreSQL
- **LLM:** StepFun (`step-3.7-flash`) via OpenAI-compatible API
- **TTS:** StepAudio 3 (`stepaudio-3-tts`), 1000-char input limit, 500-char global instruction, inline `()` performance cues
- **Search:** Tavily (optional, triggered by intent/keywords)
- **Storage:** Cloudflare R2 (S3-compatible) or local filesystem for dev

## Prerequisites

- Python 3.11+
- ffmpeg on PATH (required by pydub for audio merging)
- Cloud PostgreSQL and Redis (connection strings go in `.env`)
- API keys: StepFun, Tavily (only needed for research mode), optional R2

## Setup

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env   # then fill in connection strings and keys
alembic upgrade head
```

## Run

Terminal 1 — API server:

```bash
uvicorn app.main:app --reload --port 8000
```

Terminal 2 — Celery worker:

```bash
celery -A app.workers.celery_app worker --loglevel=info --concurrency=4
```

Terminal 3 — Frontend:

```bash
cd frontend
cp .env.example .env   # set NEXT_PUBLIC_API_BASE_URL to your API
npm install
npm run dev
```

## Quick test

```bash
# Health (DB + Redis)
curl http://localhost:8000/health

# Kick off a generation
curl -X POST http://localhost:8000/api/v1/generations \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Write a 2-minute podcast intro about AI agents for software developers","voice":"magnetic-voiced-male"}'

# Poll status (id from above)
curl http://localhost:8000/api/v1/generations/<id>

# Download merged audio when completed
curl -o out.mp3 http://localhost:8000/api/v1/generations/<id>/audio

# Script-only mode (no TTS, just the narration script)
curl -X POST http://localhost:8000/api/v1/generations \
  -H "Content-Type: application/json" \
  -d '{"prompt":"5 minute podcast about AI agents","mode":"script"}'
```

## Tests

Backend:

```bash
cd backend
pytest
```

Frontend:

```bash
cd frontend
npm run lint
npm run build
```

Unit tests run offline (chunker/validator/merger). Integration tests mock StepFun and Tavily via respx and use local storage — no API keys needed.

## Configuration

All settings are environment variables, documented in [backend/.env.example](backend/.env.example).

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | — | PostgreSQL connection string (cloud) |
| `REDIS_URL` | `redis://localhost:6379/0` | Celery broker + result backend |
| `STEP_API_KEY` | — | StepFun API key |
| `STEP_LLM_MODEL` | `step-3.7-flash` | Script generation model |
| `STEP_INTENT_MODEL` | `step-3.5-flash` | Intent analysis model |
| `STEP_TTS_MODEL` | `stepaudio-3-tts` | TTS model |
| `TAVILY_API_KEY` | — | Required only for research mode |
| `STORAGE_BACKEND` | `local` | `local` or `r2` |
| `TTS_MAX_CHARS` | `1000` | StepAudio per-request char limit |
| `MERGE_SILENCE_MS` | `350` | Silence inserted between chunks |
