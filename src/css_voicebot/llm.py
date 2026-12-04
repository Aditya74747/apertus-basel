"""Apertus v1.5 (70B by default) via an OpenAI-compatible endpoint (CSCS / Keera gateway, vLLM, or a local server)."""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache

from openai import OpenAI

from .config import settings


@lru_cache(maxsize=1)
def _client() -> OpenAI:
    if not settings.llm_configured:
        raise RuntimeError("LLM_API_KEY is not set. Copy .env.example to .env and paste the team key.")
    return OpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key or "none", timeout=60)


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
    lines = [f"Endpoint: {settings.llm_base_url}", f"Served models: {', '.join(models) or '(none listed)'}"]
    if models and settings.llm_name not in models:
        lines.append(f"WARNING: LLM_NAME={settings.llm_name!r} is not in that list. Set LLM_NAME to one of them.")
    reply = chat([{"role": "user", "content": "Antworte mit einem Wort: Was ist die Hauptstadt der Schweiz?"}],
                 max_tokens=20)
    lines.append(f"Test answer from {settings.llm_name}: {reply!r}")
    return "\n".join(lines)
