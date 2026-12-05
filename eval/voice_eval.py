"""Voice evaluation: spoken questions through speech-to-text and the full assistant.

    uv run python eval/voice_eval.py                       # all audio files in "data/elevenlabs synthetic data"
    uv run python eval/voice_eval.py --dir data --backend whisper

Each recording goes the same way as in the web assistant: transcription, then conversation.respond (guardrails,
calculator, retrieval, Apertus, output checks). There are no reference transcripts for the synthetic set, so the
checks are behavioural:
- answered:  an insurance question is not refused by a guardrail (a personal-data hand-over is allowed);
- language:  the answer is in the spoken language (Swiss German -> Standard German);
- numbers:   when the calculator ran, both totals (patient, insurer) appear in the answer;
- heard:     the start of the transcript matches the start of the file name (ElevenLabs names files after the
             first words of the script), a rough check of the transcription.
Results: eval/voice_eval_<folder>.json. Read the answers as well; the checks cannot judge the content.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIO = (".mp3", ".wav", ".m4a", ".ogg", ".webm", ".mp4")
REFUSED = {"off_topic", "injection", "scope_unavailable", "scope_invalid"}
LANG3 = {"fra": "fr", "fr": "fr", "ita": "it", "it": "it", "eng": "en", "en": "en"}


def heard(name: str, transcript: str) -> float:
    """Similarity of the file-name prefix (first words of the script) and the transcript start, 0..1."""
    m = re.search(r"elevenlabs-v\d+_(.+?)_\d{4}-\d{2}-\d{2}T", name)
    if not m:
        return -1.0
    prefix = " ".join(re.findall(r"\w+", m.group(1).lower()))
    start = " ".join(re.findall(r"\w+", transcript.lower()))[: len(prefix) + 4]
    return round(difflib.SequenceMatcher(None, prefix, start).ratio(), 2)


def money_in(text: str, value: float) -> bool:
    plain = re.sub(r"(?<=\d)['’   ](?=\d{3}\b)", "", text)
    number = f"{value:.2f}".rstrip("0").rstrip(".")
    return bool(re.search(rf"(?<![\d.,]){re.escape(number)}(?:[.,]00?)?(?![\d])", plain)) or (
        value == 0 and bool(re.search(r"\b(nichts|rien|nulla|nothing)\b", text, re.I)))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(ROOT / "data" / "elevenlabs synthetic data"))
    ap.add_argument("--backend", choices=["elevenlabs", "whisper"], default=None)
    args = ap.parse_args()

    from css_voicebot.asr import transcribe
    from css_voicebot.config import settings
    from css_voicebot.conversation import Conversation, respond
    from css_voicebot.pipeline import wrong_language

    files = sorted(p for p in Path(args.dir).iterdir() if p.suffix.lower() in AUDIO)
    backend = args.backend or settings.asr_backend
    print(f"{len(files)} recordings | ASR {backend} | answer {settings.llm_name} | guard {settings.guard_model}\n")
    rows = []
    for path in files:
        t0 = time.time()
        t = transcribe(path, backend=backend)
        t_asr = time.time() - t0
        a = respond(Conversation(), t.text)
        t_all = time.time() - t0
        want = LANG3.get((t.language or "").lower(), "de")
        problems = []
        if a.intent in REFUSED:
            problems.append(f"refused ({a.intent})")
        elif a.intent != "refer_personal_data" and wrong_language(a.text, want):
            problems.append(f"not in {want}")
        if a.calculation is not None and a.intent not in REFUSED:
            c = a.calculation
            if not (money_in(a.text, c.patient_total) and money_in(a.text, c.insurer_total)):
                problems.append(f"totals {c.patient_total:g}/{c.insurer_total:g} missing")
        similarity = heard(path.name, t.text)
        if 0 <= similarity < 0.6:
            problems.append(f"transcript start differs ({similarity})")
        row = {"file": path.name, "asr_language": t.language, "transcript": t.text, "intent": a.intent,
               "answer_lang": a.lang, "answer": a.text, "words": len(a.text.split()),
               "sources": [s.get("url") for s in a.sources], "asr_seconds": round(t_asr, 1),
               "total_seconds": round(t_all, 1), "heard": similarity, "problems": problems}
        rows.append(row)
        print(f"{'ok ' if not problems else 'BAD'} {a.intent:24} {t.language or '?':4} asr {t_asr:4.1f}s total "
              f"{t_all:4.1f}s {len(a.text.split()):3}w  {path.name[31:60]}  {'; '.join(problems)}")
        print(f"      heard:  {t.text[:150]}")
        print(f"      answer: {a.text[:220]}\n")

    ok = sum(not r["problems"] for r in rows)
    intents = {}
    for r in rows:
        intents[r["intent"]] = intents.get(r["intent"], 0) + 1
    med = sorted(r["total_seconds"] for r in rows)[len(rows) // 2] if rows else 0
    asr = sorted(r["asr_seconds"] for r in rows)[len(rows) // 2] if rows else 0
    print(f"summary: {ok}/{len(rows)} without problems | median ASR {asr}s, speech-to-answer {med}s | intents {intents}")
    slug = re.sub(r"[^a-z0-9]+", "_", Path(args.dir).name.lower()).strip("_")
    out = ROOT / "eval" / f"voice_eval_{slug}.json"
    out.write_text(json.dumps({"backend": backend, "model": settings.llm_name, "results": rows}, ensure_ascii=False,
                              indent=1), encoding="utf-8")
    print(f"details: {out}")


if __name__ == "__main__":
    main()
