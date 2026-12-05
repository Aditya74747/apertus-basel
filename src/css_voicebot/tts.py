"""Read an answer aloud with ElevenLabs.

Claris uses the female voice and Claus the male voice, in the language of the answer
(de is Swiss German). Only the answer text is sent — never the question, never audio.
If the key or the voice id is missing, callers should fall back to the browser voice.
"""

from __future__ import annotations

import os
import re

from .config import settings, voice_id

_CITATION = re.compile(r"\s*[\(\[]?\bQ\d+(?:\s*[,;]\s*Q?\d+)*\b[\)\]]?")   # [Q1], (Q1, Q3), Q2
_MARKDOWN = re.compile(r"[*#_`>\[\]]+")
_URL = re.compile(r"https?://\S+")
_BULLET = re.compile(r"(?m)^\s*[-•]\s+")
_CHF = re.compile(r"\bCHF\s*(\d[\d'’ ]*(?:[.,]\d{2})?)|(\d[\d'’ ]*(?:[.,]\d{2})?)\s*CHF\b")
CURRENCY = {"de": "Franken", "fr": "francs", "it": "franchi", "en": "francs"}
MAX_CHARS = 2500

# Natural delivery: a little expressive variation, the voice's own timbre, no exaggerated style.
VOICE_SETTINGS = {"stability": 0.45, "similarity_boost": 0.8, "style": 0.15, "use_speaker_boost": True}
# Kid mode: livelier and a touch brighter (more expressive, slightly faster), same voice.
KIDS_VOICE_SETTINGS = {"stability": 0.3, "similarity_boost": 0.8, "style": 0.5, "use_speaker_boost": True, "speed": 1.06}


def _amount(number: str, lang: str) -> str:
    n = re.sub(r"['’ ]", "", number)
    n = re.sub(r"[.,]00$", "", n)              # "300.00" -> "300"
    return f"{n} {CURRENCY.get(lang, 'Franken')}"


def plain(text: str, lang: str = "de") -> str:
    """Spoken text: no citations, Markdown, bullets or URLs; amounts as words a voice reads well."""
    cleaned = _CITATION.sub("", text or "")
    cleaned = _URL.sub("", cleaned)
    cleaned = _BULLET.sub("", cleaned)
    cleaned = _MARKDOWN.sub("", cleaned)
    cleaned = _CHF.sub(lambda m: _amount(m.group(1) or m.group(2), lang), cleaned)
    cleaned = re.sub(r"\s+([.,;:!?])", r"\1", cleaned)
    return " ".join(cleaned.split())[:MAX_CHARS]


def synthesize(text: str, lang: str, pal: str, kids: bool = False) -> bytes:
    """MP3 bytes for this penguin and language. Raises RuntimeError when TTS is not configured."""
    code = (lang or "de").lower()[:2]
    spoken = plain(text, code)
    voice = voice_id(code, pal)
    if not spoken or not settings.elevenlabs_api_key or not voice:
        raise RuntimeError("ElevenLabs TTS needs ELEVENLABS_API_KEY and a voice id for this language")
    import httpx

    model = os.getenv("ELEVENLABS_TTS_MODEL", "eleven_multilingual_v2")
    response = httpx.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
        headers={"xi-api-key": settings.elevenlabs_api_key, "accept": "audio/mpeg"},
        json={"text": spoken, "model_id": model, "voice_settings": KIDS_VOICE_SETTINGS if kids else VOICE_SETTINGS},
        timeout=60,
    )
    response.raise_for_status()
    return response.content
