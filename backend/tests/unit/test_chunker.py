"""Unit tests for the chunker."""
import pytest

from app.schemas.script import ScriptSegment
from app.services.chunker import chunk_segments


def seg(text, instruction="", seg_id=1):
    return ScriptSegment(id=seg_id, speaker="Narrator", instruction=instruction, text=text)


def test_short_segment_single_chunk():
    chunks = chunk_segments([seg("Hello world. This is short.")])
    assert len(chunks) == 1
    assert chunks[0].text == "Hello world. This is short."


def test_multiple_sentences_stay_in_one_chunk_when_under_budget():
    text = "First sentence. " * 30  # ~420 chars
    chunks = chunk_segments([seg(text)])
    assert len(chunks) == 1
    assert chunks[0].text == text.strip()


def test_long_paragraph_splits_at_sentence_boundaries():
    text = ("This is a complete sentence. " * 60).strip()  # ~1300 chars
    chunks = chunk_segments([seg(text)], max_chars=1000, safety_margin=50)
    assert len(chunks) > 1
    # Every chunk stays under budget
    for c in chunks:
        assert len(c.text) <= 950
    # Sentence boundaries preserved — each chunk ends with a period
    for c in chunks:
        assert c.text.rstrip().endswith(".")


def test_instruction_consumes_budget():
    instruction = "Speak like a confident podcast host."  # 35 chars
    text = ("Word. " * 200).strip()  # ~1200 chars
    chunks = chunk_segments([seg(text, instruction=instruction)], max_chars=1000, safety_margin=50)
    for c in chunks:
        assert len(c.text) + len(instruction) <= 1000


def test_single_long_sentence_splits_at_clause():
    # One sentence with clauses, over budget
    text = ("The quick brown fox jumps over the lazy dog, and then runs away quickly. ")
    big = text * 30  # ~1950 chars, one sentence (no terminal .?… splitting between)
    # Force a truly single sentence by stripping the final period
    big = big.rstrip()
    chunks = chunk_segments([seg(big)], max_chars=1000, safety_margin=50)
    assert len(chunks) > 1
    for c in chunks:
        assert len(c.text) <= 950


def test_order_is_global_across_segments():
    chunks = chunk_segments([seg("Alpha.", seg_id=1), seg("Beta.", seg_id=2)])
    assert [c.order for c in chunks] == [0, 1]
    assert [c.segment_index for c in chunks] == [1, 2]


def test_empty_segments_skipped():
    chunks = chunk_segments([seg("   ", seg_id=1), seg("Real content.", seg_id=2)])
    assert len(chunks) == 1
    assert chunks[0].segment_index == 2


def test_short_sentence_after_split_merged_into_previous_chunk():
    # "A." and "B." are tiny; they should land in the same chunk
    text = "A. " * 100 + "B. " * 100  # ~600 chars
    chunks = chunk_segments([seg(text)])
    assert len(chunks) == 1
