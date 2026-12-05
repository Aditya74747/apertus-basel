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


def sentence_ends(spoken: str, alignment: dict | None) -> list[float]:
    """End time, in seconds, of each sentence, from ElevenLabs character alignment."""
    if not alignment:
        return []
    chars = alignment.get("characters") or []
    ends = alignment.get("character_end_times_seconds") or []
    if not chars or len(chars) != len(ends):
        return []
    joined = "".join(chars)
    parts = [p for p in re.split(r"(?<=[.!?])\s+", (spoken or "").strip()) if p.strip()]
    if not parts:
        return [round(float(ends[-1]), 3)]
    times: list[float] = []
    cursor = 0
    for part in parts:
        at = joined.find(part, cursor)
        if at < 0:
            at = min(cursor, len(ends) - 1)
            end_i = min(len(ends) - 1, at + max(len(part) - 1, 0))
        else:
            end_i = min(len(ends) - 1, at + len(part) - 1)
            cursor = at + len(part)
        times.append(round(float(ends[end_i]), 3))
    return times


def _payload(spoken: str, kids: bool) -> dict:
    model = os.getenv("ELEVENLABS_TTS_MODEL", "eleven_multilingual_v2")
    return {"text": spoken, "model_id": model, "voice_settings": KIDS_VOICE_SETTINGS if kids else VOICE_SETTINGS}


def synthesize_timed(text: str, lang: str, pal: str, kids: bool = False) -> tuple[bytes, list[float]]:
    """MP3 plus the end time of each sentence. The times come from ElevenLabs, not from a guess.

    Falls back to audio without times if the timestamp endpoint is unavailable. The voice is still ElevenLabs.
    """
    import base64

    import httpx

    code = (lang or "de").lower()[:2]
    spoken = plain(text, code)
    voice = voice_id(code, pal)
    if not spoken or not settings.elevenlabs_api_key or not voice:
        raise RuntimeError("ElevenLabs TTS needs ELEVENLABS_API_KEY and a voice id for this language")
    headers = {"xi-api-key": settings.elevenlabs_api_key, "accept": "application/json"}
    body = _payload(spoken, kids)
    timed = httpx.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps",
        headers=headers, json=body, timeout=60,
    )
    if timed.status_code < 400:
        data = timed.json()
        audio = base64.b64decode(data.get("audio_base64") or "")
        align = data.get("alignment") or data.get("normalized_alignment") or {}
        if audio:
            return audio, sentence_ends(spoken, align)
    audio_only = httpx.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
        headers={"xi-api-key": settings.elevenlabs_api_key, "accept": "audio/mpeg"},
        json=body, timeout=60,
    )
    audio_only.raise_for_status()
    return audio_only.content, []


def synthesize(text: str, lang: str, pal: str, kids: bool = False) -> bytes:
    """MP3 bytes for this penguin and language. Raises RuntimeError when TTS is not configured."""
    audio, _times = synthesize_timed(text, lang, pal, kids)
    return audio
