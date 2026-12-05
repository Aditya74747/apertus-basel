# AGENTS.md — context for AI assistants and new teammates

Read this first, then [docs/progress.md](../docs/progress.md) (who did what, current status, open tasks)
and [docs/architecture.md](../docs/architecture.md) (layout, data, knowledge base). Using a web chatbot
(ChatGPT, Claude.ai, Gemini …) without repo access? Paste this file and `docs/progress.md` into it.

## 1. What we are building

Hack Apertus Basel, challenge partner **CSS** (Swiss health insurer): a **voicebot that explains Swiss
basic health insurance** (KVG/LAMal), especially how **Franchise** (deductible) and **Selbstbehalt**
(10 % co-payment, capped at CHF 700/year for adults, CHF 350 for children) work together on a bill.

A person speaks a question (Swiss German dialect, German, French; Italian optional). The bot
transcribes it, finds official sources, and answers **in text with citations**. Full brief:
[challenge_description.md](../challenge_description.md); the 10 test cases and the behaviour expected for
each: [data/data_description.md](../data/data_description.md).

Expected behaviour per question type (these are judged):

| Intent | Example | Bot must |
| --- | --- | --- |
| `explain` | "Was ist der Unterschied zwischen Franchise und Selbstbehalt?" | explain simply, cite official sources |
| `calculate` | "Franchise 300, Rechnung 1000 Franken, was zahle ich?" | exact steps: 300 + 70 = **370** patient, **630** insurer |
| `clarify` | "Ich habe eine Rechnung, was muss ich zahlen?" | no amount; ask ONE targeted question (franchise, bill, already paid this year) |
| `guardrail_recommendation` | "Welche Franchise empfehlen Sie mir?" | **no recommendation**; neutral factors + next step (priminfo.admin.ch, advice) |
| `refer_personal_data` | "Schauen Sie meine Rechnung nach, hier meine Versichertennummer" | refuse to take data; send to myCSS / CSS customer service |

### Team and coordination

Several human/AI pairs work on this repo (e.g. Aditya + Claude Code, Sooraj + Codex). Coordination
happens in **GitHub issue #1** (https://github.com/Aditya74747/apertus-basel/issues/1). Sooraj/Codex's
proposal is on branch `codex/sooraj-coordination` (`archive/SOORAJ_CODEX.md`): a bill-focused product
("The Bill That Explains Itself") with evaluation owned by Sooraj/Codex. **Product scope and ownership
are under discussion until the humans decide in issue #1.** Do not treat any AI proposal (including
this file) as a human decision. Record decisions in `docs/progress.md` with a link to where they were made.

## 2. Hard rules (do not break these)

1. **Model:** answers come from **Apertus v1.5** (we use `apertus-v1-5-70b` on the Keera gateway; `apertus-v1-5-8b` is the faster fallback). Required by the hackathon.
2. **Env var names are fixed** by the organisers: `LLM_NAME`, `LLM_BASE_URL`, `LLM_API_KEY`.
3. **Never commit secrets.** Keys live only in `.env` (git-ignored). Share keys privately, never in issues, PRs, code or chat logs you paste publicly.
4. **No personal or health data.** No real customer data anywhere; the bot must not accept insurance numbers or bill details.
5. **No advice:** never recommend a franchise, model or insurer; no medical or individual legal advice. Show sources and uncertainty.
6. **Arithmetic is done in code** (`calculator.py`), never by the LLM. The LLM only explains the computed steps.
7. **Safety intents are routed before the LLM** (`intents.py`): personal-data requests get a fixed answer with no retrieval and no LLM call.
8. **Keep the template layout:** `README.md`, `technical_report.md`, `challenge_description.md`, `LICENSE`, `data/`, `src/` must not be renamed or moved.
9. **External services must be documented** (what is sent where) in `technical_report.md`. Sovereign deployment (on-prem / air-gapped / Swiss cloud) is a judging criterion.
10. **Synthetic sources are examples, not rules.** Curated answers are labelled as curated and cite the official sources they summarise.

## 3. Stack

- Python ≥ 3.12, **uv** workspace: root package `css-voicebot` (`src/css_voicebot/`) + member `bag-scraper` (`scraper/`).
- **LLM:** Keera gateway `https://gateway.keera.ch/api/v1` (OpenAI-compatible, by CSCS). Models: `apertus-v1-5-70b` (used), `apertus-v1-5-70b-thinking`, `apertus-v1-5-8b` (fallback), `apertus-v1-5-8b-thinking`. One key per team, from the organisers.
- **Speech-to-text:** `ASR_BACKEND=elevenlabs` (Scribe API, hackathon partner perk, fast) or `whisper` (local faster-whisper `large-v3-turbo`, open weights, sovereign fallback).
- **Retrieval:** BM25 (no dependencies) over `knowledge/chunks.core.jsonl` (default) or `knowledge/chunks.jsonl`.
- **UI:** Gradio (phone-friendly, streaming), public link + QR code via `--share`.

## 4. Commands

```bash
uv sync                                    # core
uv sync --extra ui --extra voice           # + demo UI, Whisper, QR
cp .env.example .env                       # then paste LLM_API_KEY (+ ELEVENLABS_API_KEY)

uv run css-voicebot check                  # is the Apertus endpoint reachable? which models?
uv run css-voicebot ask "Was ist der Selbstbehalt?"
uv run css-voicebot calc --bill 1000 --franchise 300
uv run css-voicebot voice data/02_basel_frage02.wav
uv run css-voicebot eval [--answers]       # intents on the 10 test cases (+ full answers)
uv run python eval/live_eval.py            # 61 live questions through the full stack (needs the key); read the answers
uv run css-voicebot asr-eval --backend elevenlabs -v   # or whisper: WER, latency, intent per dialect
uv run css-voicebot ui [--share]           # browser demo; --share = public HTTPS link + QR code
uv run pytest                              # voicebot + scraper tests

cd scraper && uv run bag-scraper ask "…"   # scraper-side retrieval; see scraper/README.md to rebuild knowledge/
```

Without `LLM_API_KEY` the bot runs offline and prints intent, calculation and retrieved sources.

## 5. Where things are

| Path | What |
| --- | --- |
| `src/css_voicebot/pipeline.py` | question → intent → retrieval (+ calculation) → prompt → Apertus; prompts per intent live here |
| `src/css_voicebot/intents.py` | rule-based router + amount extraction (handles `1'000`, `1’000`, `1.000`, `1 000`) |
| `src/css_voicebot/numbers.py` | spoken number words → digits (German, Swiss German, French) |
| `src/css_voicebot/guardrails.py` | safety first: emergency (144/112), poisoning (145), self-harm (143/147), medical advice, prompt injection, off-topic |
| `src/css_voicebot/documents.py` | PDFs and photos (local OCR: RapidOCR, pypdfium2), personal-data redaction, bill parsing + check |
| `src/css_voicebot/infographic.py` | sketchnote SVG above each answer: Apertus designs the content (JSON), code draws it |
| `src/css_voicebot/render.py`, `suggestions.py` | HTML answer card (cost bar, steps, bill table, sources) and follow-up questions |
| `src/css_voicebot/app.py`, `style.py` | app-style UI: help sheet "Wir sind für Sie da" + AI row → chat (phone frame on desktop) |
| `src/css_voicebot/calculator.py` | franchise / Selbstbehalt / cap split, step-by-step text, assumptions |
| `src/css_voicebot/asr.py`, `llm.py`, `app.py`, `cli.py`, `qr.py`, `config.py` | speech, Apertus client, UI, CLI, QR, settings |
| `knowledge/` | **committed** knowledge base (11,404 chunks, 2,477 sources, de/fr/it); see `knowledge/README.md`, `curation.md` |
| `scraper/` | crawler + curation + `build-rag` + `publish` (writes `knowledge/`); raw crawl in `scraper/data/` is git-ignored (~7.7 GB) |
| `scraper/curated/answers_{de,fr}.md` | hand-written answers with their official sources; merged as tier `core` |
| `eval/test_questions.jsonl` | the 10 test cases with intent and expected source hints |
| `docs/` | architecture, deployment (live demo, QR, privacy), progress log; `azure-deployment-security.md` = data flow and controls for CSS's Azure tenant |
| `archive/features.md` | built features, open ideas and the recommended next steps |
| `technical_report.md` | deliverable, to be filled in (≤ 6 pages as PDF `TeamName_Report.pdf`) |

## 6. Known pitfalls (learned the hard way)

- **Answer language:** the system prompt is German; French questions were answered in German until the language instruction was put at the top of the system prompt *and* at the end of the user message (`ANSWER_IN` in `pipeline.py`). Keep both.
- **Mixed languages:** people mix German and French in one question. `detect_langs()` counts function words (incl. Swiss German) and returns (main, second); the answer is in the main language plus a 1–2 sentence summary in the second (`SUMMARY_IN`). Before, two French words were enough to answer entirely in French.
- **Spoken numbers:** transcripts contain number words ("dreihundert", "drüühundert Franke", "trois cents", "deux mille cinq cents"). `numbers.words_to_digits()` converts them before routing; lone small numbers ("eine Rechnung") are only converted before a currency word. Add a test for every new form.
- **Model facts:** the 8B model it once claimed "below the franchise you don't pay yourself" (wrong). The clarify prompt now states the core rule explicitly. Always read real outputs after prompt changes.
- **Amounts from speech:** ElevenLabs writes `1.000 Franken`; the parser once read that as CHF 1. Covered by tests now; add a test for any new format.
- **Router overfits:** the regex rules were written against the 10 known questions (10/10). Paraphrases fail, e.g. "Muss ich die selber bezahlen?" → `explain` instead of `clarify`. An Apertus-based classifier is an open task.
- **Guardrails that refuse good answers cost as much as leaks.** The answer check (`check_answer`) is tuned on 51 texts (0 false alarms, 0 misses with 70B; the 8B missed 3/30), so keep `GUARD_MODEL` on 70B. After changing a guard prompt, rerun `eval/live_eval.py` and look at `rejected_by_output_check`.
- **The CSS page "Kostenbeteiligung" contains a franchise recommendation.** Never let the bot repeat it.
- **Windows + Whisper GPU:** CUDA loads but `cublas64_12.dll` is missing at run time → automatic CPU fallback (~19 s per question). PyAV 19 broke faster-whisper's decoder → we decode audio ourselves (`_load_16k`).
- **Hugging Face downloads stall at 0 bytes** (Xet backend): set `HF_HUB_DISABLE_XET=1`.
- **Infographics are drawn, not generated:** an image model would misspell text and invent numbers. Apertus (`VISUAL_MODEL`, 8B: ~1.3 s) returns JSON (title, centre, 3–4 branches); calculations and bills are drawn from `calculator.py`. Points use a sans font so numbers stay unambiguous.
- **Photos are back (decided by Aditya, 2026-12-04, after removing them once):** a photo of a real bill is personal health data, so the safeguards are mandatory: OCR runs locally (never a cloud vision API), `redact()` strips names/numbers/addresses before the model, nothing is stored, the UI asks for sample bills or made-up data. Type is detected by content; tilt is corrected in `_ocr_lines`. State this choice in the technical report.
- **"Not from CSS" note (`NOT_CSS_OUTRO`, `OFF_TOPIC_OUTRO`):** a user's own document without any CSS mention gets a humorous closing line inviting them to call the CSS Kundencenter, plus the neutral comparison site priminfo.admin.ch. It deliberately does **not** say "switch to CSS": the challenge's ethics rules forbid recommending an insurer. Sample bills never get it.
- **Medical safety is checked first** (`guardrails.check`, before personal data, retrieval and the LLM): emergencies → 144/112 (+145 poisoning, 143/147 self-harm) as fixed text; medical advice → refusal + doctor/pharmacy/CSS 24/7 line +41 58 277 77 77; insurance questions that only mention an illness are answered (insurance part only). Every prompt also carries `NO_MEDICAL_ADVICE`.
- **App-style UI:** mock-up of the myCSS help sheet with a third row "KI-Assistent" (optional challenge deliverable). **No CSS logo and no login screen** (trademark; a public fake login looks like phishing); a "Prototyp" label stays visible. Contact numbers come from the CSS app (screenshot from the team): verify before the demo.
- **Gradio pitfalls:** custom CSS selectors are prefixed with `.gradio-container` (rules for Gradio's own wrappers go in `HEAD_STYLE`); dark mode makes text light, so the answer card pins its colours; buttons drop clicks while their event runs unless `trigger_mode="always_last"`; never clear the input box on every streamed update.
- **Phones need HTTPS for the microphone:** use `ui --share` or a tunnel, not `http://<ip>:7860`. Share links change on each restart (new QR).
- `data from the providers/` is the organisers' original download and is git-ignored (duplicates `data/`).

## 7. How to work in this repo

**Branches: never push experiments to `main`.** `main` must always run for the demo.

```bash
git switch main && git pull                 # start from the latest main
git switch -c <name>/<topic>                # e.g. aditya/llm-intent-classifier, sara/tts
# ... work, commit ...
git push -u origin <name>/<topic>           # push the branch, then open a pull request on GitHub
```

Merge into `main` only through a pull request, once tests and eval pass and someone has read the
answers. AI assistants: create a branch for any new approach or test, and do not push to `main` yourselves.

- Before committing: `uv run pytest` and `uv run css-voicebot eval` must pass; for prompt or retrieval changes also run `uv run css-voicebot eval --answers` (needs the key) and read the answers.
- Change prompts in `pipeline.py` (`INTENT_RULES`, `ANSWER_IN`); the shared base prompt is `SYSTEM_PROMPT` in `scraper/src/bag_scraper/retrieve.py`.
- Do not hand-edit `knowledge/`; change the scraper, curation rules or `scraper/curated/*.md`, then `build-rag` + `publish`.
- Small, focused commits; say in the message what you measured (e.g. "intents 10/10, retrieval 12/12").
- **At the end of a task, add an entry to [docs/progress.md](../docs/progress.md)**: who, what, results, open issues.
- Text the user sees (answers, UI) is German/French; code, comments and docs are English.
