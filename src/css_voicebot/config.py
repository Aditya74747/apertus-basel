"""Settings from environment variables (and a local .env file, if present)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    # Names required by the Hack Apertus rules.
    llm_name: str = os.getenv("LLM_NAME", "apertus-v1-5-70b")
    llm_base_url: str = os.getenv("LLM_BASE_URL", "https://gateway.keera.ch/api/v1")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    # Small, fast model for one-word checks (topic guardrail); answers use llm_name.
    guard_model: str = os.getenv("GUARD_MODEL", "apertus-v1-5-8b")
    # Designs the infographic (JSON). 8B: ~1.3 s and valid JSON; 70B: ~8 s for similar content.
    visual_model: str = os.getenv("VISUAL_MODEL", "apertus-v1-5-8b")

    # Committed knowledge base (knowledge/, built by the scraper); absolute paths stay absolute.
    rag_dir: Path = ROOT / os.getenv("RAG_DIR", "knowledge")
    rag_file: str = os.getenv("RAG_FILE", "chunks.core.jsonl")
    top_k: int = int(os.getenv("RAG_TOP_K", "5"))

    asr_model: str = os.getenv("ASR_MODEL", "large-v3-turbo")
    asr_device: str = os.getenv("ASR_DEVICE", "auto")
    asr_compute_type: str = os.getenv("ASR_COMPUTE_TYPE", "")  # default: float16 on GPU, int8 on CPU
    asr_beam_size: int = int(os.getenv("ASR_BEAM_SIZE", "3"))
    asr_cpu_threads: int = int(os.getenv("ASR_CPU_THREADS", "0"))  # 0 = library default
    # For a Hugging Face repo id as ASR_MODEL: pinned commit, folder inside the repo, and "never download".
    asr_revision: str = os.getenv("ASR_REVISION", "")
    asr_subfolder: str = os.getenv("ASR_SUBFOLDER", "")
    asr_local_only: bool = os.getenv("ASR_LOCAL_ONLY", "0") == "1"
    demo_microphone: bool = os.getenv("DEMO_MICROPHONE", "1") == "1"
    # "whisper" = local, open weights (default, sovereign). "elevenlabs" = external API: audio leaves the
    # machine, so only for synthetic/consented test audio unless the organisers allow it (see docs).
    asr_backend: str = os.getenv("ASR_BACKEND", "whisper")
    elevenlabs_api_key: str = os.getenv("ELEVENLABS_API_KEY", "")
    elevenlabs_stt_model: str = os.getenv("ELEVENLABS_STT_MODEL", "scribe_v1")

    # Demo server
    host: str = os.getenv("HOST", "0.0.0.0")
    port: int = int(os.getenv("PORT", "7860"))
    concurrency: int = int(os.getenv("DEMO_CONCURRENCY", "4"))  # parallel requests (LLM calls)

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_base_url and self.llm_api_key)


settings = Settings()
