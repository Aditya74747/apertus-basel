"""Speech-to-text. Default: local, open-weights Whisper (faster-whisper).
Optional: ASR_BACKEND=elevenlabs (Scribe API). That sends audio to an external, non-Swiss service;
the challenge allows this only for public/synthetic test data, so use it for the 10 test files or
with the organisers' explicit OK, and document it in the technical report.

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


_cpu_only = False

MODEL_FILES = ("config.json", "model.bin", "tokenizer.json", "preprocessor_config.json")


def resolve_model() -> str:
    """ASR_MODEL as a local folder or a faster-whisper name; with ASR_LOCAL_ONLY, a validated cached folder."""
    name = settings.asr_model
    if Path(name).is_dir():
        folder = Path(name)
    elif settings.asr_local_only and "/" in name:
        from huggingface_hub import snapshot_download

        sub = settings.asr_subfolder
        folder = Path(snapshot_download(name, revision=settings.asr_revision or None, local_files_only=True,
                                        allow_patterns=[f"{sub}/*"] if sub else None)) / sub
    else:
        return name
    missing = [f for f in MODEL_FILES if not (folder / f).is_file()]
    if not any(folder.glob("vocabulary.*")):
        missing.append("vocabulary.*")
    if missing:
        raise RuntimeError(f"Speech model in {folder} is incomplete, missing: {', '.join(missing)}")
    return str(folder)


@lru_cache(maxsize=2)
def _model(force_cpu: bool = False):
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:  # optional dependency
        raise RuntimeError("Speech recognition needs the 'voice' extra: uv sync --extra voice") from e
    device = "cpu" if force_cpu else settings.asr_device
    if device == "auto":
        try:
            import ctranslate2

            device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
        except Exception:
            device = "cpu"
    path, local = resolve_model(), settings.asr_local_only
    if device == "cuda":
        try:
            return WhisperModel(path, device="cuda", compute_type=settings.asr_compute_type or "float16",
                                local_files_only=local)
        except Exception as e:  # e.g. cuBLAS/cuDNN DLLs missing on Windows
            print(f"[asr] CUDA failed ({e}); falling back to CPU int8")
    compute = "int8" if device == "cuda" or force_cpu else settings.asr_compute_type or "int8"
    return WhisperModel(path, device="cpu", compute_type=compute, local_files_only=local,
                        cpu_threads=settings.asr_cpu_threads)


def effective_device() -> str:
    """Where inference really runs (not what ASR_DEVICE asked for)."""
    m = _model(_cpu_only).model
    return f"{m.device} {m.compute_type}"


def warmup() -> str:
    """Load the model and run one synthetic inference, so the first visitor does not pay for it. Raises."""
    import time

    import numpy as np

    t0 = time.perf_counter()
    noise = (np.random.default_rng(0).standard_normal(16000) * 0.01).astype(np.float32)
    _run(noise, "de", vad=False)
    info = f"model={settings.asr_model} device={effective_device()} load+warmup={time.perf_counter() - t0:.1f}s"
    print(f"[asr] ready: {info}")
    return info


def _run(samples, language: str | None, vad: bool = True):
    """One inference; falls back to CPU if the GPU libraries fail at run time."""
    global _cpu_only
    # Measured on the 10 recordings (Swiss checkpoint, CPU): these keep accuracy; beam 1 lost an amount.
    kw = dict(language=language, beam_size=settings.asr_beam_size, vad_filter=vad, temperature=0.0,
              condition_on_previous_text=False, without_timestamps=len(samples) <= 30 * 16000)
    try:
        segments, info = _model(_cpu_only).transcribe(samples, **kw)
        return " ".join(s.text.strip() for s in segments).strip(), info  # lazy: errors surface here
    except RuntimeError as e:
        if _cpu_only or not any(x in str(e).lower() for x in ("cublas", "cudnn", "cuda", ".dll")):
            raise
        print(f"[asr] GPU unusable ({e}); using CPU int8 from now on")
        _cpu_only = True
        segments, info = _model(True).transcribe(samples, **kw)
        return " ".join(s.text.strip() for s in segments).strip(), info


def _load_16k(path: str | Path):
    """Decode any audio file (wav/mp3/webm from browsers) to 16 kHz mono float32.

    Done here instead of faster_whisper.decode_audio, which passes an argument PyAV 19 removed.
    """
    import av
    import numpy as np

    resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
    chunks = []
    with av.open(str(path)) as container:
        for frame in container.decode(audio=0):
            chunks += [f.to_ndarray() for f in resampler.resample(frame)]
        chunks += [f.to_ndarray() for f in resampler.resample(None)]  # flush
    return (np.concatenate(chunks, axis=1).flatten().astype(np.float32) / 32768.0) if chunks else np.zeros(0, np.float32)


def transcribe(audio: str | Path, language: str | None = None, backend: str | None = None) -> Transcript:
    """Transcribe a .wav/.mp3 file. language=None auto-detects (de/fr/it)."""
    if (backend or settings.asr_backend) == "elevenlabs":
        return _elevenlabs(audio, language)
    text, info = _run(_load_16k(audio), language)
    return Transcript(text, info.language, info.language_probability)


def _elevenlabs(audio: str | Path, language: str | None) -> Transcript:
    """ElevenLabs Scribe speech-to-text (external API, see module docstring and docs/deployment.md)."""
    import httpx

    if not settings.elevenlabs_api_key:
        raise RuntimeError("ASR_BACKEND=elevenlabs needs ELEVENLABS_API_KEY in .env")
    data = {"model_id": settings.elevenlabs_stt_model, "tag_audio_events": "false"}
    if language:
        data["language_code"] = language
    with open(audio, "rb") as f:
        r = httpx.post(
            "https://api.elevenlabs.io/v1/speech-to-text",
            headers={"xi-api-key": settings.elevenlabs_api_key},
            data=data,
            files={"file": (Path(audio).name, f)},
            timeout=120,
        )
    r.raise_for_status()
    j = r.json()
    return Transcript(j.get("text", "").strip(), j.get("language_code", ""), j.get("language_probability", 0.0))
