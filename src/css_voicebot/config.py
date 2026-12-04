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
    llm_name: str = os.getenv("LLM_NAME", "swiss-ai/Apertus-v1.5-8B")
    llm_base_url: str = os.getenv("LLM_BASE_URL", "")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")

    rag_dir: Path = Path(os.getenv("RAG_DIR", str(ROOT / "scraper" / "data" / "rag")))
    rag_file: str = os.getenv("RAG_FILE", "chunks.core.jsonl")
    top_k: int = int(os.getenv("RAG_TOP_K", "5"))

    asr_model: str = os.getenv("ASR_MODEL", "large-v3")
    asr_device: str = os.getenv("ASR_DEVICE", "auto")

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_base_url)


settings = Settings()
