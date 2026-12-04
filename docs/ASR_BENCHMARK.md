# ASR benchmark: Swiss German Whisper Turbo

4 December 2026. Checkpoint `models/swiss/ct2`, faster-whisper 1.2.1, CTranslate2 int8.
Hardware: Intel Core Ultra 7 258V, inside a **Linux VM with 4 threads and 3 GB RAM** (not native Windows). 10 official recordings, model kept loaded within a call, CPU only.

| Setting | n | Median s | Max s | WER* | CER* | Intent | Amounts for calculation (cases 2, 9) |
|---|---|---|---|---|---|---|---|
| auto language, beam 5, default decoding | 10 | 9.77 | 23.10 | 34.0 % | 20.0 % | 10/10 | 2/2 |
| language set, beam 5, default | 10 | 5.97 | 6.49 | 21.4 % | 13.1 % | 10/10 | 2/2 |
| language set, beam 5, fast flags | 10 | 6.51 | 7.63 | 21.6 % | 12.9 % | 10/10 | 2/2 |
| language set, beam 3, fast flags (first run) | 10 | 4.91 | 5.14 | 21.4 % | 13.0 % | 10/10 | 2/2 |
| language set, beam 3, fast flags (two repeats) | 20 | 5.03 | 6.00 | 21.4 % | 13.0 % | 20/20 | 2/2 |
| language set, beam 1, fast flags | 10+10 | 4.19 / 5.11 | 5.49 | 22.4 % | 13.1 % | 9/10 | **1/2: lost "tausend"** |

Fast flags: temperature 0, `condition_on_previous_text=False`, `without_timestamps=True`.
*Against the written wording in the challenge data, not verbatim dialect transcripts.

"Language set" means French for cases 3 and 4, German otherwise. This is **not** automatic language detection.

## Findings
1. Auto detection labelled 9 of 10 recordings French in my run, and 10 of 10 in `bench_swiss_beam1.txt` from native Windows (8/10 intents there).
2. Setting the language cut median time by about 40 % and WER from 34 % to 21 %.
3. The encoder alone takes **about 3.7 s** for 3, 12 or 28 s of audio (fixed 30 s window). The 1-1.5 s target is therefore out of reach for this model on this CPU setup.
4. Beam 1 is not worth it: no reliable speed gain, and an amount was lost.
5. Timings vary by about 1 s between runs. p95 is not meaningful at this sample size.

## Implemented (commit `51e0875`)
- "Ich spreche" selector (default German/Swiss German; French, Italian, automatic).
- Beam 3 default with fast flags; `ASR_CPU_THREADS`; `eval/asr_bench.py --forced`.
- 203 tests passed, 3 skipped. The selector was not tried in a browser or with a microphone.

## Not tested
Threads 8 and 12, memory use, per-recording corrections and negations, unseen utterances, Parakeet, OpenVINO (GPU/NPU not visible in the VM), Hugging Face GPU (needs approval), French or Italian with automatic mode after the change.

## Run next, natively in PowerShell
```powershell
cd <your-clone>
git fetch origin claude/integration-fixes
git switch claude/integration-fixes
uv sync --extra ui --extra voice
uv run hf download gcoli/whisper-large-v3-turbo-swiss-german-mit --revision 540fb2e7a9135048963c5de9822579c96f8962e5 --include "ct2/*" --local-dir models\swiss
$env:ASR_MODEL="models\swiss\ct2"
foreach ($t in 4,8) { $env:ASR_CPU_THREADS="$t"; "threads $t"; uv run python eval\asr_bench.py --forced }

# Parakeet (about 633 MB, CC BY 4.0)
uv run hf download Thuul/swiss-parakeet-ultra --revision ed269f70b86bf2f438549f2217917123b00ad08f --include "sherpa-onnx/*" --local-dir models\parakeet
uv run --with sherpa-onnx python eval\parakeet_bench.py models\parakeet\sherpa-onnx 4

# Which accelerators exist?
uv run --with openvino python -c "import openvino as ov; print(ov.Core().available_devices)"
```
Use synthetic data only. The Parakeet script is untested with the real model.

Adopt Parakeet only if it keeps all amounts and French, and is clearly faster. Attribution is required (CC BY 4.0); upstream licences and organiser permission are still to be checked.

## Merge status
- `main` (`bfcfd65`) is already contained.
- `yu` (`3450b83`) conflicts in `conversation.py`, `intents.py`, `pipeline.py`, `docs/progress.md`, `features.md`. Not merged; agree an owner with Jiaqi first.
- Published as branch `claude/integration-fixes`; no pull request, not deployed.
