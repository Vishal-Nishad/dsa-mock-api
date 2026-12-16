"""Small Groq chat client for the AI coach (overview, hints, reviews, debrief).

Every failure becomes AIUnavailableError, so callers can fall back to text
built without AI or show "AI is busy". Tests patch ``chat``.
"""

import json
import logging

import httpx

from dsa_mock_api.core.config import settings

logger = logging.getLogger(__name__)

BUSY_MESSAGE = "The AI coach is busy right now. Try again in a minute."


class AIUnavailableError(Exception):
    def __init__(self, message: str = BUSY_MESSAGE):
        super().__init__(message)
        self.message = message


_client: httpx.Client | None = None


def _http() -> httpx.Client:
    """One kept-alive connection, IPv4 only.

    On some networks Groq's IPv6 address connects slowly or not at all, and
    each new connection then waited ~20 s before falling back to IPv4.
    """
    global _client
    if _client is None:
        _client = httpx.Client(
            timeout=httpx.Timeout(settings.COACH_TIMEOUT_SECONDS, connect=5.0),
            transport=httpx.HTTPTransport(local_address="0.0.0.0", retries=1),
        )
    return _client


def _request(model: str, messages: list[dict], max_tokens: int, json_mode: bool):
    body: dict = {
        "model": model,
        "messages": messages,
        "temperature": 0.4,
        "max_tokens": max_tokens,
    }
    if "gpt-oss" in model:
        # Reasoning tokens count against max_tokens; keep reasoning short.
        body["reasoning_effort"] = "low"
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    return _http().post(
        settings.GROQ_API_URL,
        headers={
            "Authorization": f"Bearer {settings.GROQ_API_KEY}",
            "Content-Type": "application/json",
        },
        json=body,
    )


def chat(
    messages: list[dict],
    *,
    model: str,
    max_tokens: int,
    json_mode: bool = False,
) -> str:
    """Return the reply text, or raise AIUnavailableError."""
    if not settings.GROQ_API_KEY:
        raise AIUnavailableError(
            "The AI coach is not set up on the server (GROQ_API_KEY is empty)."
        )

    try:
        response = _request(model, messages, max_tokens, json_mode)
        if response.status_code in (400, 404) and model != settings.GROQ_MODEL:
            # The configured model may have been retired by Groq: fall back
            # to the importer's model rather than failing.
            logger.warning(
                "Groq refused model %s (HTTP %s); retrying with %s",
                model,
                response.status_code,
                settings.GROQ_MODEL,
            )
            response = _request(settings.GROQ_MODEL, messages, max_tokens, json_mode)
    except httpx.HTTPError as exc:
        logger.warning("Groq request for the AI coach failed: %s", exc)
        raise AIUnavailableError() from exc

    if response.status_code in (413, 429):
        raise AIUnavailableError(
            "The AI coach reached the free per-minute limit. Try again in a minute."
        )
    if response.status_code >= 400:
        logger.warning(
            "Groq returned HTTP %s for the AI coach: %s",
            response.status_code,
            response.text[:300],
        )
        raise AIUnavailableError()

    try:
        content = response.json()["choices"][0]["message"]["content"] or ""
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise AIUnavailableError() from exc

    content = content.strip()
    if not content:
        raise AIUnavailableError()
    return content


def chat_json(
    messages: list[dict],
    *,
    model: str,
    max_tokens: int,
) -> dict:
    """Like chat, but the reply must be a JSON object."""
    content = chat(messages, model=model, max_tokens=max_tokens, json_mode=True)
    start, end = content.find("{"), content.rfind("}")
    if start == -1 or end <= start:
        raise AIUnavailableError()
    try:
        value = json.loads(content[start : end + 1])
    except json.JSONDecodeError as exc:
        raise AIUnavailableError() from exc
    if not isinstance(value, dict):
        raise AIUnavailableError()
    return value
