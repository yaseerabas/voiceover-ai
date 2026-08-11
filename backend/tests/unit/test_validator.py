"""Unit tests for the script validator."""
from app.schemas.script import ScriptSegment
from app.services.validator import balanced_parentheses, clean_script, clean_text


def test_strips_markdown_heading():
    assert clean_text("# Welcome") == "Welcome"


def test_strips_markdown_bold_and_italic():
    assert clean_text("This is **bold** and *italic* text") == "This is bold and italic text"


def test_strips_urls():
    assert clean_text("See https://example.com/page and www.test.org now") == "See and now"


def test_strips_code_blocks_and_inline_code():
    assert clean_text("```python\ncode here\n``` then `inline`") == "then inline"


def test_strips_tables():
    # Per SRS §9, tables are removed entirely (not kept as text)
    text = "| Col A | Col B |\n|-------|-------|\n| 1 | 2 |"
    assert clean_text(text) == ""


def test_strips_html_and_ssml():
    assert clean_text("<speak>Hello <break time='1s'/> world</speak>") == "Hello world"


def test_strips_unsupported_symbols():
    assert clean_text("Hello [world] {there} ~tilda~") == "Hello world there tilda"


def test_normalizes_whitespace():
    assert clean_text("Line one.\n\n   Line two.  ") == "Line one. Line two."


def test_balanced_parentheses():
    assert balanced_parentheses("(excited) Hello (pause) world")
    assert not balanced_parentheses("(excited Hello")


def test_clean_script_drops_empty_and_invalid():
    segments = [
        ScriptSegment(id=1, speaker="N", instruction="", text="# Only heading"),
        ScriptSegment(id=2, speaker="N", instruction="", text="   "),
        ScriptSegment(id=3, speaker="N", instruction="", text="(excited) Real content here."),
    ]
    cleaned = clean_script(segments)
    # Heading text is preserved (marker stripped); whitespace-only dropped; balanced () kept
    assert len(cleaned) == 2
    assert cleaned[0].text == "Only heading"
    assert cleaned[1].text == "(excited) Real content here."
