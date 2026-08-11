"""Shared test fixtures.

The app is wired to a temp SQLite DB, local storage in a temp dir, and the
external HTTP clients (StepFun, Tavily) are mocked via respx.
"""
import os
import tempfile
from pathlib import Path

import pytest

# Point settings at test values BEFORE importing the app
TEST_ENV = {
    "DATABASE_URL": "sqlite://",
    "REDIS_URL": "redis://localhost:6379/15",
    "STEP_API_KEY": "test-step-key",
    "TAVILY_API_KEY": "test-tavily-key",
    "STORAGE_BACKEND": "local",
    "CELERY_TASK_ALWAYS_EAGER": "true",
    "TTS_MAX_CHARS": "1000",
    "TTS_SAFETY_MARGIN": "50",
}
os.environ.update(TEST_ENV)

import respx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import engine as app_engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Generation, GenerationMode, GenerationStatus, OutputFormat  # noqa: E402
from app.models.enums import ChunkStatus  # noqa: E402


@pytest.fixture
def test_env(tmp_path):
    """Point storage at a temp dir and clear the storage singleton."""
    from app.services import storage as storage_mod

    settings = get_settings()
    settings.local_audio_dir = str(tmp_path / "audio")
    storage_mod._backend = None
    yield settings
    storage_mod._backend = None


@pytest.fixture
def client(test_env):
    """TestClient with an in-memory SQLite DB (StaticPool: one shared connection)."""
    from sqlalchemy.pool import StaticPool

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides.clear()
    from app.api.deps import get_db

    app.dependency_overrides[get_db] = override_get_db

    # Swap the module-level engine/session used by orchestrator/tasks
    import app.db.session as session_mod
    import app.services.orchestrator as orch_mod
    import app.workers.tasks as tasks_mod

    session_mod.engine = engine
    session_mod.SessionLocal = testing_session
    orch_mod._SessionLocal = testing_session
    tasks_mod._SessionLocal = testing_session

    # Clear global SessionLocal reference in orchestrator
    from app.db import session as _s
    _s.SessionLocal = testing_session
    orch_mod.SessionLocal = testing_session
    tasks_mod.SessionLocal = testing_session

    with TestClient(app) as c:
        yield c, testing_session


def make_generation(session) -> Generation:
    gen = Generation(
        prompt="Write a 2-minute podcast intro about AI agents",
        content_type="podcast",
        language="English",
        duration="2 minutes",
        voice_id="magnetic-voiced-male",
        creativity=0.5,
        research_mode=False,
        output_format=OutputFormat.mp3,
        mode=GenerationMode.audio,
        status=GenerationStatus.queued,
        progress=5,
    )
    session.add(gen)
    session.commit()
    session.refresh(gen)
    return gen
