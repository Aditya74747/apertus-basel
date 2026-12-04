"""Swiss Parakeet Ultra (sherpa-onnx int8) on the 10 recordings. NOT YET RUN with the real model.

    uv run --with sherpa-onnx python eval/parakeet_bench.py models/parakeet/sherpa-onnx [threads]
"""

import json
import statistics
import sys
import time
from pathlib import Path

import sherpa_onnx

from css_voicebot.asr import _load_16k
from css_voicebot.intents import classify

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    folder, threads = Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 4
    t0 = time.perf_counter()
    rec = sherpa_onnx.OfflineRecognizer.from_transducer(
        **{k: str(folder / f"{k}.int8.onnx") for k in ("encoder", "decoder", "joiner")},
        tokens=str(folder / "tokens.txt"), num_threads=threads, model_type="nemo_transducer",
        decoding_method="greedy_search")
    print(f"load {time.perf_counter() - t0:.1f}s threads={threads} device=cpu")
    rows = [json.loads(x) for x in (ROOT / "eval" / "test_questions.jsonl").open(encoding="utf-8") if x.strip()]
    times, ok = [], 0
    for run in range(3):
        for row in rows:
            samples = _load_16k(ROOT / "data" / Path(row["audio"]).with_suffix(".wav").name)
            t0 = time.perf_counter()
            stream = rec.create_stream()
            stream.accept_waveform(16000, samples)
            rec.decode_stream(stream)
            times.append(time.perf_counter() - t0)
            if run == 0:
                intent = classify(stream.result.text)
                ok += intent.name == row["intent"]
                print(f"{row['id']:>2} {times[-1]:5.2f}s intent={intent.name} franchise={intent.franchise} "
                      f"bill={intent.bill}\n    {stream.result.text}")
    times.sort()
    print(f"\nn={len(times)} median={statistics.median(times):.2f}s p95={times[int(len(times) * .95) - 1]:.2f}s "
          f"max={times[-1]:.2f}s intents={ok}/{len(rows)}")


if __name__ == "__main__":
    main()
