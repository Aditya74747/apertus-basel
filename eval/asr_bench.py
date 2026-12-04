"""Benchmark one speech configuration on the 10 official recordings (settings come from ASR_* variables).

    ASR_BEAM_SIZE=1 uv run python eval/asr_bench.py > bench_beam1.txt

Prints transcripts: check every amount and negation by hand. Intent alone does not prove correctness.
"""

import json
import statistics
import sys
import time
from pathlib import Path

from css_voicebot.asr import effective_device, transcribe, warmup
from css_voicebot.config import settings
from css_voicebot.intents import classify

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    print(warmup(), f"beam={settings.asr_beam_size}")
    times, ok = [], 0
    rows = [json.loads(x) for x in (ROOT / "eval" / "test_questions.jsonl").open(encoding="utf-8") if x.strip()]
    for row in rows:
        audio = ROOT / "data" / Path(row["audio"]).with_suffix(".wav").name
        t0 = time.perf_counter()
        hint = ("fr" if row["dialect"].startswith("Franz") else "de") if "--forced" in sys.argv else None
        tr = transcribe(audio, language=hint, backend="whisper")
        times.append(time.perf_counter() - t0)
        intent = classify(tr.text)
        ok += intent.name == row["intent"]
        print(f"{row['id']:>2} {row['dialect']:<12} {times[-1]:5.2f}s lang={tr.language} intent={intent.name} "
              f"amounts={intent.amounts}\n    {tr.text}")
    print(f"\ndevice={effective_device()} n={len(times)} median={statistics.median(times):.2f}s "
          f"max={max(times):.2f}s intents={ok}/{len(rows)}")


if __name__ == "__main__":
    main()
