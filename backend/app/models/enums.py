"""Shared enum values for the pipeline."""
from enum import Enum


class GenerationStatus(str, Enum):
    queued = "queued"
    analyzing = "analyzing"
    searching = "searching"
    scripting = "scripting"
    validating = "validating"
    chunking = "chunking"
    synthesizing = "synthesizing"
    merging = "merging"
    completed = "completed"
    failed = "failed"


class GenerationMode(str, Enum):
    audio = "audio"
    script = "script"


class ChunkStatus(str, Enum):
    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class OutputFormat(str, Enum):
    mp3 = "mp3"
    wav = "wav"
    flac = "flac"
    opus = "opus"
    pcm = "pcm"
