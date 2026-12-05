"""Apertus v1.5 (70B by default) via an OpenAI-compatible endpoint (CSCS / Keera gateway, vLLM, or a local server)."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from functools import lru_cache
from urllib.parse import urlsplit, urlunsplit

from openai import OpenAI

from .config import settings

logger = logging.getLogger(__name__)


def _configured_models() -> tuple[tuple[str, str], ...]:
    return (
        ("LLM_NAME", settings.llm_name),
        ("GUARD_MODEL", settings.guard_model),
        ("VISUAL_MODEL", settings.visual_model),
    )


def _display_endpoint(base_url: str) -> str:
    """Display endpoint location without URL credentials or query parameters."""
    try:
        parts = urlsplit(base_url)
        if not parts.scheme or not parts.hostname:
            return "<configured endpoint>"
        host = f"[{parts.hostname}]" if ":" in parts.hostname else parts.hostname
        authority = f"{host}:{parts.port}" if parts.port else host
        return urlunsplit((parts.scheme, authority, parts.path, "", ""))
    except ValueError:
        return "<configured endpoint>"


@lru_cache(maxsize=1)
def _client() -> OpenAI:
    if not settings.llm_configured:
        raise RuntimeError("LLM_API_KEY is not set. Copy .env.example to .env and paste the team key.")
    return OpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key or "none", timeout=60)


def validate_models() -> tuple[str, ...]:
    """Best-effort startup check; model-list support is not required for operation."""
    if not settings.llm_configured:
        return ()
    try:
        client = _client().with_options(timeout=5.0)
        served = {model.id for model in client.models.list().data}
    except Exception as exc:
        logger.warning(
            "Configured model validation unavailable; startup continues (error=%s status=%s)",
            type(exc).__name__, getattr(exc, "status_code", None),
        )
        return ()
    if not served:
        logger.warning("Endpoint returned no model IDs; configured model support was not verified.")
        return ()
    missing = tuple(name for name, model in _configured_models() if model not in served)
    for name, model in _configured_models():
        if model not in served:
            logger.warning("Configured %s=%s is not listed by the endpoint.", name, model)
    return missing


def chat(messages: list[dict], temperature: float = 0.2, max_tokens: int = 700, model: str | None = None) -> str:
    resp = _client().chat.completions.create(
        model=model or settings.llm_name, messages=messages, temperature=temperature, max_tokens=max_tokens
    )
    return (resp.choices[0].message.content or "").strip()


def stream(messages: list[dict], temperature: float = 0.2, max_tokens: int = 700) -> Iterator[str]:
    """Yield text pieces as Apertus writes them (much better perceived latency in the demo)."""
    for event in _client().chat.completions.create(
        model=settings.llm_name, messages=messages, temperature=temperature, max_tokens=max_tokens, stream=True
    ):
        if event.choices and event.choices[0].delta.content:
            yield event.choices[0].delta.content


def check() -> str:
    """List the models the endpoint serves and send one test message. Raises on failure."""
    models = [m.id for m in _client().models.list().data]
    served = set(models)
    lines = [f"Endpoint: {_display_endpoint(settings.llm_base_url)}",
             f"Served models: {', '.join(models) or '(none listed)'}"]
    if models:
        for name, model in _configured_models():
            if model not in served:
                lines.append(f"WARNING: {name}={model!r} is not in that list.")
    reply = chat([{"role": "user", "content": "Antworte mit einem Wort: Was ist die Hauptstadt der Schweiz?"}],
                 max_tokens=20)
    lines.append(f"Test answer from {settings.llm_name}: {reply!r}")
    return "\n".join(lines)
