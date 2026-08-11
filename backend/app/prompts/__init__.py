"""System prompts and JSON schemas for the StepFun LLM calls."""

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

SCRIPT_SYSTEM_PROMPT = """You are the script writer for an AI voice-over generation platform.
Write a narration script optimized for text-to-speech synthesis.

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
      "instruction": "string — natural-language voice direction compatible with StepAudio (max 200 chars), e.g. 'Warm and energetic'",
      "text": "string — the narration text to be spoken"
    }
  ]
}
- Split the script into segments at natural boundaries (intro, sections, conclusion).
- Each segment text must be complete sentences suitable for speech.
- You may include inline voice instructions in parentheses like (excited) or (pause) directly in the text — content in parentheses will not be spoken.
- Do not put the whole script in one segment; use multiple segments.
- Match the requested duration, language, and voice style."""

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
                    "instruction": {"type": "string"},
                    "text": {"type": "string"},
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
