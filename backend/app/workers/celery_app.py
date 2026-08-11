"""Celery application — Redis broker + result backend."""
import sys
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from celery import Celery

from app.core.config import get_settings

settings = get_settings()


def _redis_url(url: str) -> str:
    """Ensure a rediss:// URL carries the ssl_cert_reqs param Celery requires."""
    parts = urlsplit(url)
    if parts.scheme != "rediss":
        return url
    params = dict(parse_qsl(parts.query))
    params.setdefault("ssl_cert_reqs", "CERT_REQUIRED")
    return urlunsplit(parts._replace(query=urlencode(params)))


broker_url = _redis_url(settings.redis_url)

celery_app = Celery(
    "voiceover",
    broker=broker_url,
    backend=broker_url,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_always_eager=settings.celery_task_always_eager,
    task_eager_propagates=False,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    # billiard's prefork pool does not work reliably on Windows (spawn cannot
    # inherit the pool's semaphore/pipe handles → WinError 5/6). The pipeline
    # is mostly I/O-bound (LLM, TTS, Redis), so threads is a safe fallback.
    worker_pool="threads" if sys.platform == "win32" else "prefork",
)
