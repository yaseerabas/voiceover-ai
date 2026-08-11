"""Tavily web search integration (SRS §7)."""
import httpx

from app.core.config import get_settings

TAVILY_SEARCH_URL = "https://api.tavily.com/search"


def search(query: str, limit: int | None = None) -> list[dict]:
    """Search the web via Tavily. Returns a list of result dicts.

    Each result contains at least: title, url, content.
    """
    settings = get_settings()
    if not settings.tavily_api_key:
        return []

    payload = {
        "query": query,
        "max_results": limit or settings.search_result_limit,
        "include_answer": True,
    }
    with httpx.Client(timeout=30) as client:
        resp = client.post(
            TAVILY_SEARCH_URL,
            headers={"Authorization": f"Bearer {settings.tavily_api_key}"},
            json=payload,
        )
        resp.raise_for_status()
        data = resp.json()
    return data.get("results", [])


def build_context(results: list[dict], max_chars: int = 4000) -> str:
    """Condense Tavily results into a context block for the script LLM."""
    if not results:
        return ""
    parts = []
    budget = max_chars
    for result in results:
        title = result.get("title", "").strip()
        content = (result.get("content") or "").strip()
        url = result.get("url", "").strip()
        block = f"- {title}: {content}" + (f" ({url})" if url else "")
        if len(block) > budget:
            block = block[:budget].rstrip() + "…"
        parts.append(block)
        budget -= len(block)
        if budget <= 0:
            break
    return "\n".join(parts)
