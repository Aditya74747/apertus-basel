"""Apertus via an OpenAI-compatible endpoint (CSCS / Keera gateway, vLLM, or a local server)."""

from __future__ import annotations

from functools import lru_cache

from openai import OpenAI

from .config import settings


@lru_cache(maxsize=1)
def _client() -> OpenAI:
    if not settings.llm_configured:
        raise RuntimeError("LLM_BASE_URL is not set. Copy .env.example to .env and fill it in.")
    return OpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key or "none")


def chat(messages: list[dict], temperature: float = 0.2, max_tokens: int = 700) -> str:
    resp = _client().chat.completions.create(
        model=settings.llm_name,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return (resp.choices[0].message.content or "").strip()
