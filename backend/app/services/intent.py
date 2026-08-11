"""Intent analysis service — determines generation strategy via the StepFun LLM."""
import re
from dataclasses import dataclass, field

from openai import OpenAI

from app.core.config import get_settings
from app.prompts import INTENT_JSON_SCHEMA, INTENT_SYSTEM_PROMPT

# Keyword triggers that force research mode (SRS §7)
SEARCH_TRIGGER_PATTERN = re.compile(
    r"\b(latest|today|recent(?:ly)?|research|statistics?|current events?|"
    r"references?|factual information|what happened|breaking news)\b",
    re.IGNORECASE,
)

VALID_CONTENT_TYPES = {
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
}


@dataclass
class Intent:
    content_type: str = "podcast"
    research_required: bool = False
    language: str = "English"
    duration: str = "auto"
    voice_style: str = "Professional"
    search_query: str | None = field(default=None)


def _extract_search_query(prompt: str) -> str | None:
    """Best-effort extraction of a searchable query from the prompt."""
    prompt = re.sub(r"\b(?:generate|write|create|make|produce)\b", "", prompt, flags=re.IGNORECASE)
    prompt = re.sub(r"\b(?:a|an|the|minute|minutes|podcast|commercial|advertisement|story|"
                    r"audiobook|about|on|for|in|with|using)\b", "", prompt, flags=re.IGNORECASE)
    prompt = re.sub(r"\s+", " ", prompt).strip(" ,.;:")
    return prompt or None


def _clean_intent(data: dict) -> Intent:
    content_type = data.get("content_type", "podcast")
    if content_type not in VALID_CONTENT_TYPES:
        content_type = "podcast"
    return Intent(
        content_type=content_type,
        research_required=bool(data.get("research_required", False)),
        language=str(data.get("language", "English")),
        duration=str(data.get("duration", "auto")),
        voice_style=str(data.get("voice_style", "Professional")),
        search_query=_extract_search_query(str(data.get("search_query", "")) or ""),
    )


def analyze(prompt: str, research_mode: bool = False) -> Intent:
    """Analyze the prompt and return generation intent.

    `research_mode` from the request acts as a hard override — if the user asked
    for research, we always search. Search-trigger keywords in the prompt also
    force research on (SRS §7).
    """
    settings = get_settings()
    client = OpenAI(api_key=settings.step_api_key, base_url=settings.step_base_url)
    try:
        response = client.chat.completions.create(
            model=settings.step_intent_model,
            messages=[
                {"role": "system", "content": INTENT_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
            max_tokens=300,
        )
        content = response.choices[0].message.content or "{}"
        data = __import__("json").loads(content)
        intent = _clean_intent(data)
    except Exception:
        # Fall back to heuristic defaults on any LLM failure — never block the pipeline.
        intent = Intent(
            content_type="podcast",
            research_required=False,
            language="English",
            duration="auto",
            voice_style="Professional",
            search_query=_extract_search_query(prompt),
        )

    if research_mode or SEARCH_TRIGGER_PATTERN.search(prompt):
        intent.research_required = True
    if not intent.search_query:
        intent.search_query = _extract_search_query(prompt)
    return intent
