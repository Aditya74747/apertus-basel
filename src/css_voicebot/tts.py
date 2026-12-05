"""Read an answer aloud with ElevenLabs.

Claris uses the female voice and Claus the male voice, in the language of the answer
(de is Swiss German). Only the answer text is sent — never the question, never audio.
If the key or the voice id is missing, callers should fall back to the browser voice.
"""

from __future__ import annotations

import os
import re

from .config import settings, voice_id

_MARKDOWN = re.compile(r"[*#_`>\[\]]+")
_URL = re.compile(r"https?://\S+")
MAX_CHARS = 2500


def plain(text: str) -> str:
    """Spoken text: no Markdown, no URLs, capped so a long answer cannot run away."""
    cleaned = _URL.sub("", _MARKDOWN.sub("", text or ""))
    return " ".join(cleaned.split())[:MAX_CHARS]


def synthesize(text: str, lang: str, pal: str) -> bytes:
    """MP3 bytes for this penguin and language. Raises RuntimeError when TTS is not configured."""
    spoken = plain(text)
    voice = voice_id(lang, pal)
    if not spoken or not settings.elevenlabs_api_key or not voice:
        raise RuntimeError("ElevenLabs TTS needs ELEVENLABS_API_KEY and a voice id for this language")
    import httpx

    model = os.getenv("ELEVENLABS_TTS_MODEL", "eleven_multilingual_v2")
    response = httpx.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
        headers={"xi-api-key": settings.elevenlabs_api_key, "accept": "audio/mpeg"},
        json={"text": spoken, "model_id": model},
        timeout=60,
    )
    response.raise_for_status()
    return response.content
