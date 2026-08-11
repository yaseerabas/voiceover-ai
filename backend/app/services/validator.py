"""Script validation — pure functions, no I/O.

Goal: strip markdown/URLs/HTML/SSML *markers* while preserving the visible
narration text (e.g. `**bold**` → `bold`, not ``).
"""
import re

from app.schemas.script import ScriptSegment

# Unsupported symbols / characters to strip from narration text
_UNSUPPORTED = re.compile(r"[`~#^|{}<>\[\]]")

# Note: patterns with a capture group keep the group as the replacement (the
# visible text); patterns without a group replace with a space.
_MARKDOWN_PATTERNS = [
    (re.compile(r"```[\s\S]*?```"), " "),  # fenced code blocks → drop entirely
    (re.compile(r"`([^`]*)`"), r"\1"),  # inline code → keep inner text
    (re.compile(r"!\[([^\]]*)\]\([^)]*\)"), r"\1"),  # images → alt text
    (re.compile(r"\[([^\]]*)\]\([^)]*\)"), r"\1"),  # links → link text
    (re.compile(r"^#{1,6}\s*", re.MULTILINE), ""),  # heading markers
    (re.compile(r"^\s*[-*+]\s+", re.MULTILINE), " "),  # bullet markers
    (re.compile(r"^\s*\d+\.\s+", re.MULTILINE), " "),  # numbered list markers
    (re.compile(r"^\s*>\s*", re.MULTILINE), " "),  # blockquote markers
    (re.compile(r"\*\*([^*]+)\*\*"), r"\1"),  # bold → keep inner
    (re.compile(r"__([^_]+)__"), r"\1"),  # bold (alt) → keep inner
    (re.compile(r"\*([^*]+)\*"), r"\1"),  # italic → keep inner
    (re.compile(r"_([^_]+)_"), r"\1"),  # italic (alt) → keep inner
    (re.compile(r"^\s*\|.*\|\s*$", re.MULTILINE), " "),  # table rows → drop
    (re.compile(r"^\s*:?-{3,}:?\s*$", re.MULTILINE), " "),  # table separators → drop
]

_URL_PATTERN = re.compile(r"https?://\S+|www\.\S+")

_TAG_PATTERN = re.compile(r"<[^>]+>")  # HTML/XML/SSML tags

_WHITESPACE = re.compile(r"\s+")

_MAX_SEGMENT_CHARS = 1500


def clean_text(text: str) -> str:
    """Strip markdown/URL/tag markers and unsupported symbols; keep narration words."""
    for pattern, repl in _MARKDOWN_PATTERNS:
        text = pattern.sub(repl, text)
    text = _URL_PATTERN.sub(" ", text)
    text = _TAG_PATTERN.sub(" ", text)
    text = _UNSUPPORTED.sub(" ", text)
    text = _WHITESPACE.sub(" ", text)
    return text.strip()


def balanced_parentheses(text: str) -> bool:
    """True if ( inline instructions are balanced — StepAudio requires this."""
    return text.count("(") == text.count(")")


def validate_segment(segment: ScriptSegment) -> str | None:
    """Return an error message if the segment is invalid, else None."""
    cleaned = clean_text(segment.text)
    if not cleaned:
        return "empty text after cleaning"
    if len(cleaned) > _MAX_SEGMENT_CHARS:
        return f"text exceeds {_MAX_SEGMENT_CHARS} chars"
    if not balanced_parentheses(cleaned):
        return "unbalanced parentheses in text"
    return None


def clean_script(segments: list[ScriptSegment]) -> list[ScriptSegment]:
    """Clean and validate all segments; drop invalid ones."""
    cleaned: list[ScriptSegment] = []
    for segment in segments:
        text = clean_text(segment.text)
        if not text or len(text) > _MAX_SEGMENT_CHARS:
            continue
        segment.text = text
        if balanced_parentheses(text):
            cleaned.append(segment)
    return cleaned
