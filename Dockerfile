# CSS voicebot: one container with the app, the BM25 index (knowledge/) and local OCR.
# Answers come from Apertus on the Keera gateway (CSCS), speech-to-text from ElevenLabs.
# Keys are NOT in the image: pass LLM_API_KEY and ELEVENLABS_API_KEY as environment variables.
#
#   docker build -t css-voicebot .
#   docker run --env-file .env -p 7860:7860 css-voicebot            # Gradio app  (APP=ui, default)
#   docker run --env-file .env -e APP=web -p 7860:7860 css-voicebot # portal widget (if the branch has web.py)
#
# Run exactly ONE container: conversations live in this process's memory (see docs/deploy-jelastic.md).
# DEMO_CONCURRENCY=16: answers mostly wait for Apertus, so 16 in parallel is cheap. Measured with a simulated
# 6 s Apertus, 30 users at once: slowest answer 52 s with 4, 27 s with 8, 18 s with 16. Lower it if the
# gateway starts answering 429 (too many requests).

FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH" \
    HOST=0.0.0.0 \
    PORT=7860 \
    APP=ui \
    ASR_BACKEND=elevenlabs \
    LLM_NAME=apertus-v1-5-70b \
    LLM_BASE_URL=https://gateway.keera.ch/api/v1 \
    RAG_FILE=chunks.core.jsonl \
    DEMO_CONCURRENCY=16 \
    GRADIO_ANALYTICS_ENABLED=False \
    HF_HUB_DISABLE_TELEMETRY=1

# OpenCV (used by the local OCR) needs these two system libraries
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.12.17 /uv /usr/local/bin/uv

WORKDIR /app

# 1) dependencies only (cached as long as the lock file does not change)
COPY pyproject.toml uv.lock README.md ./
COPY scraper/pyproject.toml scraper/README.md scraper/
RUN uv sync --frozen --no-dev --extra ui --no-install-workspace

# 2) the code, the committed knowledge base and the two synthetic sample bills
COPY src src
COPY scraper/src scraper/src
COPY knowledge knowledge
COPY data/synthetic_leistungsabrechnung.pdf data/synthetic_leistungsabrechnung_v2.pdf data/
RUN uv sync --frozen --no-dev --extra ui \
    && useradd --create-home --uid 1000 app

# not root; Gradio writes uploads to /tmp, which this user may use
USER app
EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/', timeout=4)"

CMD ["sh", "-c", "exec css-voicebot \"$APP\""]
