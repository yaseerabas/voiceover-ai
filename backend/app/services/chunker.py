"""Script chunking — split segments into TTS-compatible chunks.

StepAudio 3 accepts up to 1,000 characters per synthesis request. Chunks are
built by accumulating full sentences up to a budget of max_chars minus the
length of the segment's global instruction minus a safety margin (inline ()
instructions in the text also consume budget).
"""
from dataclasses import dataclass

from app.schemas.script import ScriptSegment

_SENTENCE_END = ".!?…"
_CLAUSE_BREAKS = [":", ";", ",", " — ", " - ", "…"]


@dataclass
class Chunk:
    segment_index: int
    order: int
    instruction: str
    text: str


def _split_sentences(text: str) -> list[str]:
    """Split text into sentences, preserving trailing punctuation."""
    sentences: list[str] = []
    current = ""
    for char in text:
        current += char
        if char in _SENTENCE_END:
            sentences.append(current.strip())
            current = ""
    if current.strip():
        sentences.append(current.strip())
    return [s for s in sentences if s]


def _split_long_sentence(sentence: str) -> list[str]:
    """Last resort: split an over-long sentence at clause boundaries."""
    best = None
    for break_str in _CLAUSE_BREAKS:
        idx = sentence.rfind(break_str)
        if idx > 0:
            best = (idx + len(break_str), break_str)
            break
    if best:
        idx, break_str = best
        head, tail = sentence[:idx].strip(), sentence[idx:].strip()
        if head and tail:
            return [head, tail]
    return [sentence]


def _parts_within_budget(text: str, budget: int) -> list[str]:
    """Split a single paragraph into pieces respecting sentence boundaries and budget."""
    parts: list[str] = []
    current = ""
    for sentence in _split_sentences(text):
        if len(sentence) > budget:
            # Over-budget sentence: split at clause boundaries, then fill current buffer
            for piece in _split_long_sentence(sentence):
                piece = piece.strip()
                if not piece:
                    continue
                if len(piece) > budget:
                    # Even a clause exceeds budget — hard split as absolute last resort
                    while len(piece) > budget:
                        parts.append(piece[:budget].strip())
                        piece = piece[budget:]
                    piece = piece.strip()
                if current and len(current) + 1 + len(piece) > budget:
                    parts.append(current.strip())
                    current = piece
                else:
                    current = f"{current} {piece}".strip() if current else piece
            continue
        if current and len(current) + 1 + len(sentence) > budget:
            parts.append(current.strip())
            current = sentence
        else:
            current = f"{current} {sentence}".strip() if current else sentence
    if current.strip():
        parts.append(current.strip())
    return parts


def chunk_segments(
    segments: list[ScriptSegment],
    max_chars: int = 1000,
    safety_margin: int = 50,
) -> list[Chunk]:
    """Chunk all segments into TTS units. Order is global across segments."""
    chunks: list[Chunk] = []
    order = 0
    for segment in segments:
        text = segment.text.strip()
        if not text:
            continue
        instruction = (segment.instruction or "").strip()
        budget = max_chars - len(instruction) - safety_margin
        if budget < 100:
            budget = max_chars - safety_margin
        for part in _parts_within_budget(text, budget):
            chunks.append(
                Chunk(
                    segment_index=segment.id,
                    order=order,
                    instruction=instruction,
                    text=part,
                )
            )
            order += 1
    return chunks
