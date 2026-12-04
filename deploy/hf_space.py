"""Deploy the voicebot demo to a Hugging Face Space (stable HTTPS URL for the QR code).

    uv run python deploy/hf_space.py --space <hf-user>/css-voicebot             # build + upload
    uv run python deploy/hf_space.py --space <hf-user>/css-voicebot --dry-run   # build only (build/hf-space)

Needs a Hugging Face token with write access: `HF_TOKEN=hf_...` in the environment or .env,
or a prior `hf auth login`. Secrets (LLM_API_KEY, ELEVENLABS_API_KEY) are read from .env and stored as
Space *secrets* (encrypted, not visible in the Space files). They never enter the repository.

Default: Whisper runs on the Space itself (checkpoints preloaded at build time), answers via Apertus on
the Keera gateway. The microphone is off unless --allow-microphone. Hugging Face is not Swiss hosting:
synthetic data only, and document this in the report. Paid hardware needs the account owner's approval.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / "build" / "hf-space"

# Settings the Space gets as plain variables (visible) or secrets (encrypted).
VARIABLES = {
    "LLM_NAME": "apertus-v1-5-70b",
    "LLM_BASE_URL": "https://gateway.keera.ch/api/v1",
    "RAG_FILE": "chunks.core.jsonl",
    "DEMO_CONCURRENCY": "4",
}
SECRETS = ["LLM_API_KEY"]

# Pinned speech checkpoints (both MIT), preloaded at build time. "swiss" is the original publisher's
# CTranslate2 folder, so no third-party mirror is involved.
ASR_MODELS = {
    "baseline": ("mobiuslabsgmbh/faster-whisper-large-v3-turbo", "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf", ""),
    "swiss": ("gcoli/whisper-large-v3-turbo-swiss-german-mit", "540fb2e7a9135048963c5de9822579c96f8962e5", "ct2"),
}
ASR_FILES = ("config.json", "model.bin", "preprocessor_config.json", "tokenizer.json", "vocabulary.json")


def preload_yaml() -> str:
    lines = ["preload_from_hub:"]
    for repo, revision, sub in ASR_MODELS.values():
        files = ",".join(f"{sub}/{f}" if sub else f for f in ASR_FILES)
        lines.append(f"  - {repo} {files} {revision}")
    return "\n".join(lines) + "\n"


def variables(asr: str, model: str, beam: int, gpu: bool, microphone: bool) -> dict[str, str]:
    v = {**VARIABLES, "ASR_BACKEND": asr, "DEMO_MICROPHONE": "1" if microphone else "0"}
    if asr == "whisper":
        repo, revision, sub = ASR_MODELS[model]
        v.update(ASR_MODEL=repo, ASR_REVISION=revision, ASR_SUBFOLDER=sub, ASR_LOCAL_ONLY="1",
                 ASR_BEAM_SIZE=str(beam), ASR_DEVICE="cuda" if gpu else "cpu",
                 ASR_COMPUTE_TYPE="float16" if gpu else "int8")
    return v

APP_PY = '''"""Hugging Face Space entry point."""
import os
import site
import sys
from pathlib import Path

# GPU only: CTranslate2 needs the pip-installed cuBLAS/cuDNN on LD_LIBRARY_PATH before Python starts.
libs = [str(p) for s in site.getsitepackages() for p in Path(s).glob("nvidia/*/lib")]
if libs and not os.environ.get("CSS_LIBS_SET"):
    os.environ["CSS_LIBS_SET"] = "1"
    os.environ["LD_LIBRARY_PATH"] = ":".join(libs + [os.environ.get("LD_LIBRARY_PATH", "")])
    os.execv(sys.executable, [sys.executable, *sys.argv])

sys.path.insert(0, str(Path(__file__).parent / "src"))

from css_voicebot.app import launch  # noqa: E402

launch()
'''

README = """---
title: Krankenversicherung einfach erklärt
emoji: 🩺
colorFrom: red
colorTo: gray
sdk: gradio
sdk_version: {gradio}
python_version: "3.12"
app_file: app.py
pinned: false
header: mini
license: apache-2.0
short_description: Voicebot on Swiss health insurance (Apertus v1.5 70B)
{preload}---

Hack Apertus Basel prototype (CSS challenge). Speak or type a question about Franchise and
Selbstbehalt and get an answer with sources. Answers come from Apertus v1.5 70B (CSCS, Keera gateway);
{speech} General information only, no personal advice.
Test environment on Hugging Face (not Swiss hosting): use synthetic data only.
Please do not say personal or health data. Source code: https://github.com/Aditya74747/apertus-basel
"""


def build(asr: str = "whisper", gpu: bool = False) -> Path:
    import gradio

    if STAGE.exists():
        shutil.rmtree(STAGE)
    (STAGE / "src" / "bag_scraper").mkdir(parents=True)
    (STAGE / "knowledge").mkdir()
    shutil.copytree(ROOT / "src" / "css_voicebot", STAGE / "src" / "css_voicebot",
                    ignore=shutil.ignore_patterns("__pycache__"))
    # The retriever is stdlib-only; the rest of the scraper (crawler deps) is not needed at runtime.
    for f in ("__init__.py", "retrieve.py"):
        shutil.copy(ROOT / "scraper" / "src" / "bag_scraper" / f, STAGE / "src" / "bag_scraper" / f)
    shutil.copy(ROOT / "knowledge" / VARIABLES["RAG_FILE"], STAGE / "knowledge" / VARIABLES["RAG_FILE"])
    (STAGE / "data").mkdir()  # the synthetic sample bills behind the "Beispielrechnung" buttons
    for pdf in ("synthetic_leistungsabrechnung.pdf", "synthetic_leistungsabrechnung_v2.pdf"):
        shutil.copy(ROOT / "data" / pdf, STAGE / "data" / pdf)
    (STAGE / "app.py").write_text(APP_PY, encoding="utf-8")
    (STAGE / "README.md").write_text(README.format(
        gradio=gradio.__version__, preload=preload_yaml() if asr == "whisper" else "",
        speech="Speech recognition runs with Whisper on this Space." if asr == "whisper"
        else "Speech recognition uses ElevenLabs Scribe (external service)."), encoding="utf-8")
    speech = ""
    if asr == "whisper":
        speech = "faster-whisper==1.2.1\nctranslate2==4.9.1\n"
        if gpu:
            speech += "nvidia-cublas-cu12\nnvidia-cudnn-cu12==9.*\n"
    (STAGE / "requirements.txt").write_text(
        speech +
        "openai>=1.50\npython-dotenv>=1.0\nhttpx>=0.27\nqrcode[pil]>=8.0\n"
        # documents: text PDFs; scans and photos via local OCR (CPU, no system packages)
        "pypdf>=5.0\npypdfium2>=4.30\nrapidocr-onnxruntime>=1.4\nnumpy\npillow\n", encoding="utf-8"
    )
    return STAGE


def upload(space: str, private: bool, hardware: str, asr: str, space_vars: dict[str, str]) -> None:
    from huggingface_hub import HfApi

    env = {**dotenv_values(ROOT / ".env"), **os.environ}
    secrets = SECRETS + (["ELEVENLABS_API_KEY"] if asr == "elevenlabs" else [])
    missing = [s for s in secrets if not env.get(s)]
    if missing:
        sys.exit(f"Missing in .env: {', '.join(missing)}")
    api = HfApi(token=env.get("HF_TOKEN"))
    print(f"Logged in to Hugging Face as: {api.whoami()['name']}")
    # Free cpu-basic Gradio Spaces need HF PRO (since late 2026); paid hardware is billed to the account
    # (the hackathon's $10 HF credit covers cpu-upgrade for a long time).
    api.create_repo(space, repo_type="space", space_sdk="gradio", private=private, exist_ok=True,
                    space_hardware=hardware)
    for k, v in space_vars.items():
        api.add_space_variable(space, k, v)
    for k in secrets:
        api.add_space_secret(space, k, env[k])
    api.upload_folder(repo_id=space, repo_type="space", folder_path=str(STAGE),
                      commit_message="Deploy css-voicebot demo")
    url = f"https://{space.replace('/', '-').replace('_', '-').lower()}.hf.space"
    print(f"\nSpace page: https://huggingface.co/spaces/{space}")
    print(f"App URL (for the QR code): {url}")
    print(f"QR code:  uv run css-voicebot qr {url}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--space", required=True, help="<hf-user-or-org>/<space-name>")
    p.add_argument("--private", action="store_true", help="private Space (visitors would need HF access)")
    p.add_argument("--hardware", default="cpu-upgrade",
                   help="Space hardware: cpu-upgrade (paid, ~$0.03/h, default) or cpu-basic (needs HF PRO)")
    p.add_argument("--asr", choices=["whisper", "elevenlabs"], default="whisper")
    p.add_argument("--asr-model", choices=list(ASR_MODELS), default="baseline")
    p.add_argument("--beam", type=int, default=3)
    p.add_argument("--allow-microphone", action="store_true",
                   help="live voices go to Hugging Face: only with the organisers' permission")
    p.add_argument("--dry-run", action="store_true", help="only build the folder in build/hf-space")
    args = p.parse_args()
    gpu = args.hardware.startswith(("t4", "l4", "a10"))
    space_vars = variables(args.asr, args.asr_model, args.beam, gpu, args.allow_microphone)
    print(f"Built {build(args.asr, gpu)}")
    for k, v in space_vars.items():
        print(f"  {k}={v}")
    if not args.dry_run:
        upload(args.space, args.private, args.hardware, args.asr, space_vars)


if __name__ == "__main__":
    main()
