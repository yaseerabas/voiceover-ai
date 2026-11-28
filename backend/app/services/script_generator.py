"""Script generation service — StepFun LLM via OpenAI-compatible API."""
import json
import logging

from openai import OpenAI
from pydantic import ValidationError

from app.core.config import get_settings
from app.prompts import SCRIPT_JSON_SCHEMA, SCRIPT_SYSTEM_PROMPT
from app.schemas.script import ScriptOutput
from app.services.intent import Intent

logger = logging.getLogger(__name__)

_USER_TEMPLATE = """Generate a {content_type} narration script.

User request: {prompt}
Language: {language}
Target duration: {duration}
Voice style: {voice_style}
{research_context}Make the delivery genuinely performed: choose a clear persona and emotional arc,
set the overall tone in each segment's "instruction", and add purposeful inline
performance cues in parentheses in the spoken text. Keep every segment under
1,000 characters.

Return only a JSON object conforming to the specified schema."""


def _build_user_message(prompt: str, intent: Intent, search_context: str = "") -> str:
    research = ""
    if search_context:
        research = (
            "Use the following researched facts and cite them naturally in the narration:\n"
            f"{search_context}\n\n"
        )
    return _USER_TEMPLATE.format(
        content_type=intent.content_type,
        prompt=prompt,
        language=intent.language,
        duration=intent.duration,
        voice_style=intent.voice_style,
        research_context=research,
    )


def generate(prompt: str, intent: Intent, search_context: str = "", creativity: float = 0.5) -> ScriptOutput:
    """Generate a structured narration script. One retry on parse/validation failure."""
    settings = get_settings()
    client = OpenAI(api_key=settings.step_api_key, base_url=settings.step_base_url)

    user_message = _build_user_message(prompt, intent, search_context)
    temperature = max(0.2, min(1.0, creativity))

    last_error: Exception | None = None
    for attempt in range(2):
        try:
            response = client.chat.completions.create(
                model=settings.step_llm_model,
                messages=[
                    {"role": "system", "content": SCRIPT_SYSTEM_PROMPT},
                    {"role": "user", "content": user_message},
                ],
                response_format={"type": "json_object"},
                temperature=temperature,
                max_tokens=4000,
            )
            content = response.choices[0].message.content or ""
            data = json.loads(content)
            script = ScriptOutput.model_validate(data)
            # Drop empty segments before returning
            script.segments = [s for s in script.segments if s.text.strip()]
            if not script.segments:
                raise ValueError("script contains no non-empty segments")
            return script
        except (json.JSONDecodeError, ValidationError, ValueError, KeyError) as exc:
            last_error = exc
            logger.warning("script generation attempt %d failed: %s", attempt + 1, exc)
    raise RuntimeError(f"script generation failed after retries: {last_error}")
