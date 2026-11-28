"""System prompts and JSON schemas for the StepFun LLM calls."""
from pathlib import Path

INTENT_SYSTEM_PROMPT = """You are the intent analyzer for a voice-over generation platform.
Analyze the user's request and return a JSON object with exactly these keys:
- "content_type": one of ["podcast", "commercial", "advertisement", "story", "audiobook", "meditation", "educational", "announcement", "news", "promotional"]
- "research_required": boolean — true if the prompt needs up-to-date or factual information from the web
- "language": string — the language to generate in, e.g. "English"
- "duration": string — the requested length, e.g. "5 minutes" (or "auto" if unspecified)
- "voice_style": string — a short delivery description, e.g. "Professional", "Warm", "Energetic"
Return only the JSON object. No markdown, no commentary."""

INTENT_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "content_type": {
            "type": "string",
            "enum": [
                "podcast",
                "commercial",
                "advertisement",
                "story",
                "audiobook",
                "meditation",
                "educational",
                "announcement",
                "news",
                "promotional",
            ],
        },
        "research_required": {"type": "boolean"},
        "language": {"type": "string"},
        "duration": {"type": "string"},
        "voice_style": {"type": "string"},
    },
    "required": ["content_type", "research_required", "language", "duration", "voice_style"],
    "additionalProperties": False,
}

# The StepAudio 3 scripting skill is the source of truth for how delivery cues
# are written. Load it from the repo so the prompt and the skill never drift.
_SKILL_PATH = (
    Path(__file__).resolve().parents[3]
    / ".agents"
    / "skills"
    / "stepaudio-3-tts-scripting"
    / "SKILL.md"
)

# Used only when the skill file is not present (e.g. a slim deployment image).
_FALLBACK_TTS_SKILL = """Write natural, expressive scripts for StepFun's stepaudio-3-tts model.
Put global delivery guidance (tone, persona, pacing, energy) in each segment's "instruction" field (max 500 chars).
Put inline performance cues in parentheses directly in the spoken text, for example "(cold laugh)", "(excited)", "(hesitating, slightly softer)".
Text inside parentheses is never spoken. Keep words that must be spoken outside parentheses.
Keep every segment's text under 1,000 characters; split longer passages at sentence boundaries."""


def _load_tts_skill() -> str:
    try:
        raw = _SKILL_PATH.read_text(encoding="utf-8")
    except OSError:
        return _FALLBACK_TTS_SKILL

    # Drop the YAML frontmatter; keep the human-readable skill body.
    if raw.startswith("---"):
        end = raw.find("\n---", 3)
        if end != -1:
            raw = raw[end + 4 :]
    body = raw.strip()
    return body or _FALLBACK_TTS_SKILL


SCRIPT_SYSTEM_PROMPT = (
    """You are the script writer for an AI voice-over generation platform.
Write a narration script optimized for text-to-speech synthesis with StepFun's
`stepaudio-3-tts` model. The script must sound like a person performing it, not
like text being read aloud.

Follow this StepAudio 3 TTS scripting skill for every segment:

<stepaudio-3-tts-scripting>
"""
    + _load_tts_skill()
    + """
</stepaudio-3-tts-scripting>

HARD REQUIREMENTS:
- Return ONLY a single JSON object. No markdown, no code fences, no commentary.
- Do NOT use markdown formatting, tables, HTML, XML, or SSML.
- The JSON must match exactly this schema:
{
  "title": "string — short, descriptive title",
  "language": "string",
  "estimated_duration": integer — estimated seconds of spoken audio,
  "segments": [
    {
      "id": integer,
      "speaker": "string — e.g. Narrator",
      "instruction": "string — global voice direction for this segment (max 500 chars), e.g. 'Warm, reflective, slow pace with audible breaths'",
      "text": "string — the narration text to be spoken, with inline () performance cues"
    }
  ]
}
- Split the script into segments at natural boundaries (intro, sections, conclusion).
- Every segment's "instruction" is sent to StepAudio as global guidance for that
  segment. Use it for persona, emotional tone, pacing, energy, and mic style.
- Inside "text", use inline parenthetical cues such as (laughs softly),
  (excited), (pauses), (voice drops), or (hesitating) immediately before the
  phrase they govern. Use them sparingly and purposefully, not on every sentence.
- Parentheses are never spoken by StepAudio 3. Never put words that must be
  heard inside parentheses.
- Each segment's "text" must stay under 1,000 characters. Prefer 2-6 sentences
  per segment and split long passages instead of exceeding the limit.
- Do not put the whole script in one segment; use multiple segments.
- Match the requested duration, language, and voice style. Write in the
  requested language but keep the "instruction" field in English.
"""
)

SCRIPT_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "language": {"type": "string"},
        "estimated_duration": {"type": "integer"},
        "segments": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "speaker": {"type": "string"},
                    "instruction": {"type": "string", "maxLength": 500},
                    "text": {"type": "string", "maxLength": 1000},
                    "pause_duration": {"type": "integer"},
                    "estimated_characters": {"type": "integer"},
                },
                "required": ["id", "speaker", "instruction", "text"],
                "additionalProperties": True,
            },
        },
    },
    "required": ["title", "language", "estimated_duration", "segments"],
    "additionalProperties": True,
}
