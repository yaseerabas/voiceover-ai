"""Storage backends — local filesystem or Cloudflare R2 (S3-compatible)."""
import os
import uuid
from abc import ABC, abstractmethod
from pathlib import Path

from app.core.config import get_settings

AUDIO_SUBDIR = "audio"
FINAL_SUBDIR = "final"

# Browsers need a real audio MIME type to play a file (and R2 will otherwise
# serve objects as application/octet-stream).
MEDIA_TYPES = {
    "mp3": "audio/mpeg",
    "wav": "audio/wav",
    "flac": "audio/flac",
    "opus": "audio/ogg",
    "pcm": "audio/L16",
}


def media_type_for(key: str) -> str:
    suffix = key.rsplit(".", 1)[-1].lower()
    return MEDIA_TYPES.get(suffix, "application/octet-stream")


class StorageBackend(ABC):
    @abstractmethod
    def save(self, key: str, data: bytes) -> str: ...

    @abstractmethod
    def read(self, key: str) -> bytes: ...

    @abstractmethod
    def url(self, key: str, expires: int = 3600) -> str | None: ...


class LocalBackend(StorageBackend):
    """Filesystem storage for local development and tests."""

    def __init__(self, root: str):
        self.root = Path(root)

    def _resolve(self, key: str) -> Path:
        # Prevent path traversal
        path = (self.root / key).resolve()
        if not str(path).startswith(str(self.root.resolve())):
            raise ValueError("invalid storage key")
        return path

    def save(self, key: str, data: bytes) -> str:
        path = self._resolve(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return str(path)

    def read(self, key: str) -> bytes:
        return self._resolve(key).read_bytes()

    def url(self, key: str, expires: int = 3600) -> str | None:
        # Local files served by FastAPI at a static route; no expiry semantics.
        return f"/audio/{key}"


class R2Backend(StorageBackend):
    """Cloudflare R2 via boto3 (S3-compatible)."""

    def __init__(self, settings):
        import boto3

        self.bucket = settings.r2_bucket
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.r2_endpoint_url,
            aws_access_key_id=settings.r2_access_key_id,
            aws_secret_access_key=settings.r2_secret_access_key,
            region_name=settings.r2_region,
        )

    def save(self, key: str, data: bytes) -> str:
        self.client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=data,
            ContentType=media_type_for(key),
        )
        return key

    def read(self, key: str) -> bytes:
        resp = self.client.get_object(Bucket=self.bucket, Key=key)
        return resp["Body"].read()

    def url(self, key: str, expires: int = 3600) -> str | None:
        return self.client.generate_presigned_url(
            "get_object", Params={"Bucket": self.bucket, "Key": key}, ExpiresIn=expires
        )


_backend: StorageBackend | None = None


def get_storage() -> StorageBackend:
    global _backend
    if _backend is not None:
        return _backend
    settings = get_settings()
    if settings.storage_backend == "r2":
        _backend = R2Backend(settings)
    else:
        _backend = LocalBackend(settings.local_audio_dir)
    return _backend


def chunk_key(generation_id: str, chunk_id: str, fmt: str) -> str:
    return f"{AUDIO_SUBDIR}/{generation_id}/{chunk_id}.{fmt}"


def final_key(generation_id: str, fmt: str) -> str:
    return f"{FINAL_SUBDIR}/{generation_id}.{fmt}"


def new_temp_path(suffix: str) -> Path:
    """A temp path for merge intermediates on the worker host."""
    from tempfile import gettempdir

    return Path(gettempdir()) / f"vo-{uuid.uuid4().hex}{suffix}"
