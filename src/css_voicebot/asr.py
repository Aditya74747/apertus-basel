"""Speech-to-text with a local, open-weights Whisper model (faster-whisper).

Install with:  uv sync --extra voice
Whisper writes Swiss German as Standard German text, which is what the retriever expects.
To try: a Swiss-German fine-tuned Whisper checkpoint (set ASR_MODEL to its path / HF id,
converted to CTranslate2 format) and compare word error rates per dialect on data/*.wav.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .config import settings


@dataclass
class Transcript:
    text: str
    language: str
    language_probability: float


@lru_cache(maxsize=1)
def _model():
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:  # optional dependency
        raise RuntimeError("Speech recognition needs the 'voice' extra: uv sync --extra voice") from e
    device = settings.asr_device
    if device == "auto":
        try:
            import ctranslate2

            device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
        except Exception:
            device = "cpu"
    compute = "float16" if device == "cuda" else "int8"
    return WhisperModel(settings.asr_model, device=device, compute_type=compute)


def transcribe(audio: str | Path, language: str | None = None) -> Transcript:
    """Transcribe a .wav/.mp3 file. language=None lets Whisper detect de/fr/it."""
    segments, info = _model().transcribe(str(audio), language=language, beam_size=5, vad_filter=True)
    text = " ".join(s.text.strip() for s in segments).strip()
    return Transcript(text, info.language, info.language_probability)
