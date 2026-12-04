# Progress log

Newest entries first. At the end of every task, add one: **who, date, what changed, what was measured,
what is still open.** Keep it short; details belong in commits and in `docs/architecture.md`.

## Status at a glance (2026-12-04)

| Area | State |
| --- | --- |
| Knowledge base | ✅ `knowledge/` committed: 11,404 curated chunks, 2,477 sources, de/fr/it; retrieval hit@5 12/12 on the test cases |
| Apertus backend | ✅ `apertus-v1-5-70b` on the Keera gateway (since 2026-12-04 evening; 8B before), answers in 2–5 s, streamed |
| Languages | ✅ de / Swiss German / fr, mixed de+fr questions (answer + summary in the second language), spoken number words |
| Calculator | ✅ exact; sample bills Anna (570/630), Lea (1,200/0) and test Q2/Q9 (370/630) covered by tests |
| Intent routing | ⚠️ 10/10 on the known test questions, but rule-based: misses paraphrases |
| Speech-to-text | ✅ ElevenLabs Scribe 1.3–2.4 s; Whisper local works but CPU-only on the dev laptop (~19 s) |
| Voice → answer | ✅ 4–5 s end to end with 8B (Scribe + Apertus); live Space at https://aditya747-css-voicebot.hf.space |
| Live demo (QR) | 🟡 ready (`ui --share`), not yet run publicly; stable hosting (HF Space) not set up |
| Technical report, video, pitch deck | ❌ not started |

## Open tasks (unassigned unless a name is given)

1. **Apertus-based intent classifier** (JSON output), with the regex router as a fallback. Test it on *new* phrasings, not only the 10 known ones.
2. **Answer quality on test case 5** ("Franchise schon erreicht"): the answer still says "first you pay the franchise". Make the prompt use what the user said.
3. **Write a paraphrase test set** (e.g. 30 questions: 3 new phrasings per test case, de/fr) and track intent accuracy + answer correctness.
4. **Demo hosting:** run `ui --share` on the venue Wi-Fi early; decide on a Hugging Face Space for a stable QR URL (the $10 HF credit is available).
5. **Ask the organisers** whether live visitor audio may go to ElevenLabs; otherwise use `ASR_BACKEND=whisper` for the live demo (needs CUDA DLLs for speed, see AGENTS.md §6).
6. **Optional TTS read-out** (stretch goal): ElevenLabs voice of a consenting team member, or an open-weights TTS.
7. **Fill in `data/*.txt`** with exact dialect transcripts → real WER per dialect.
8. **Deliverables:** `technical_report.md` + `TeamName_Report.pdf` (≤ 6 pages; models, versions, licences, data, external services, architecture, limitations), demo video ≤ 2 min, pitch deck ≤ 10 slides, public GitHub repo.

## 2026-12-04: AI assistant — Apertus guardrail configuration and failure handling

- Semantic scope API failures and malformed classifier labels now remain distinct from genuine off-topic classifications. Both fail closed, but technical failures receive a clear technical fallback instead of the generic off-topic response; logs omit prompts, user data and credentials.
- Unset or blank guard/visual model overrides now use `LLM_NAME`. UI startup performs an optional, best-effort model-list check and continues when the endpoint does not support listing; no per-turn inference was added.
- Added regression coverage for valid and invalid scope labels, endpoint errors, output-validation failure, model defaults and safe diagnostics. Added test-wide offline LLM isolation so the suite does not call a developer-configured endpoint; model behavior is mocked where needed.
- **Measured:** full suite 260 passed. No dependencies installed; no commit, push or merge.
- **Open:** the local `.env` was not read or modified because the file-access request was denied. The requested live end-to-end retest of both insurance questions, including latency and generated answer/source validation, was not run. Verify `GUARD_MODEL` and `VISUAL_MODEL` manually when access is available; local model-list checks are best-effort only.

## 2026-12-04 (later): AI assistant — targeted privacy and guardrail review fixes

- Emergency, poisoning and self-harm verdicts now take precedence over personal-data handover in `pipeline.prepare`; synthetic mixed-input regressions assert fixed replies and no retrieval or LLM calls.
- Currency-labelled amounts through CHF 1,000,000 no longer trigger numeric-identifier screening, while identifier-like numbers remain blocked. General insurance coverage questions are preserved; first-person medical details receive a targeted fixed privacy response before retrieval/model use and are not retained in conversation history.
- Numeric franchise follow-ups now accept only the existing adult/child tiers from `calculator.py`; invalid tiers keep the clarification pending and list the supported values.
- Added mocked output-gate tests for medical treatment, dosage, deductible and plan recommendations plus a neutral factual explanation. These verify the semantic classifier path; the local syntax/source checks alone do not semantically identify all advice.
- **Measured:** targeted safety/conversation tests 105 passed; full suite 247 passed with one optional SOCKS warning. No dependencies installed or model calls added; no commit, push or merge.
- **Open:** semantic output filtering remains model-dependent; local privacy patterns cannot detect every possible sensitive disclosure. No live model or latency benchmark was run.

## 2026-12-04 (late): AI Safety and Guardrails — local privacy and follow-up validation

- Added deterministic pre-LLM screening for common identifier-like numbers, emails and labelled account data; emergency routes still take priority. Health-specific wording is generalized before model prompts, displayed question state and conversation history; generated output with detected identifiers is rejected before semantic output checking.
- Numeric follow-ups now require the expected slot and plausible bounds (bill up to CHF 1,000,000; franchise up to CHF 2,500 / CHF 600 for children; amount already paid up to the franchise). Invalid answers receive a local clarification without retrieval or an LLM call. Deterministic calculations are unchanged.
- Added synthetic, mocked regressions for zero-width-obfuscated identifiers, emails, health-detail redaction, memory/output handling, follow-up bypasses, wrong slots, invalid ranges, and valid 370/630 calculations.
- **Measured:** full suite 214 passed, one optional SOCKS dependency warning; focused safety/conversation/calculator set 151 passed. Ruff reports existing baseline findings in touched modules; no dependency was installed. No commit, push or merge.
- **Open (as recorded at the time):** regex checks cannot recognize every unlabelled name or sensitive detail; external ASR may receive audio before transcript screening. Health-specific coverage questions were generalized at this stage; see the later review entry above for refined disclosure handling.

## Decisions (and why)

- **Apertus 70B (decided by Aditya, 2026-12-04):** better language following and answers; with streaming the first text still appears after 0.1–0.6 s. Answers are capped at ~120 words. Not the `-thinking` variants: arithmetic is in code. The 8B is one line in `.env` away (`LLM_NAME`).
- **Calculator in code:** the sample-bill numbers are judged and an 8B model makes arithmetic and rule errors.
- **Safety intents before the LLM:** refusal and hand-over behaviour must not depend on the model.
- **BM25, not embeddings (for now):** works offline/air-gapped, exact legal terms matter; dense retrieval is a possible upgrade.
- **Curated knowledge base committed in `knowledge/`:** teammates can run the bot right after cloning; raw crawl (~7.7 GB) stays local.
- **ElevenLabs as default STT on the dev machine, Whisper kept:** Scribe is ~10× faster here; Whisper is the sovereign, open-weights option for the report and a fallback if the API or Wi-Fi fails.

---

## 2026-12-04 (night, later): Aditya, with Claude Code: photos back, "not from CSS" note, dark-mode contrast

- **Decision (Aditya): photos re-enabled** ("📷 Foto einer Rechnung" in the chat tools, camera or gallery). Safeguards: local OCR (RapidOCR), redaction before the model, nothing stored, notice to prefer sample bills. Type detected by content; scanned PDFs OCR'd. Tilted/blurred bill photo verified to the centime in tests.
- **"Not from CSS" note:** users' own documents without a CSS mention end with a humorous invitation to the CSS Kundencenter + priminfo.admin.ch; off-topic documents (e.g. a pizza receipt) get a separate funny refusal note. No "switch to CSS" (ethics rule: no insurer recommendation); one-line change if the organisers allow it.
- **Contrast audit** (every visible text element, WCAG AA, phone/desktop, light/dark, live Space): 69 problems found (dark mode white-on-white outside the card, avatar, bar labels, links) and fixed; 0 now. Citations "(Q1, Q3)" render as chips. Starter chips hide after the first answer.
- Tests 118 passed, intents 10/10.

## 2026-12-04 (late night): Aditya, with Claude Code: no images, medical safety, app-style UI (branch `aditya/privacy-medical-safety`)

- **Decision (Aditya):** no camera, no image upload, no OCR (data protection). Removed from UI, code and dependencies; text PDFs only, checked by content; scans and renamed photos refused. Sample bills Anna/Lea load with one tap.
- **Medical safety:** emergencies (chest pain, breathing, unconscious, bleeding, stroke) → 144 / 112; poisoning → 145; self-harm → 143 / 147 / 144; all fixed text, checked before anything else, no follow-ups. Medical advice (symptoms, medicines, dosage, de/fr/it/dialect) refused with doctor/pharmacy/CSS 24/7 line. Insurance questions mentioning an illness still answered (insurance part only, verified live: physiotherapy question).
- **App-style UI:** start screen = help sheet "Wir sind für Sie da" (Kundencenter 0844 277 277, medizinische Beratung 24/7 +41 58 277 77 77, tap-to-call) + new row "KI-Assistent" → chat with bubbles, infographic + card, follow-up chips, composer at the bottom; phone frame on desktop, full screen on phones. No CSS logo, no login (impersonation/phishing risk); "Prototyp" label.
- **Fixed:** dark mode made answer text white on white; inputs were wiped by every streamed update; clicks during an answer were silently dropped (now queued).
- **Measured (Edge):** desktop/phone/dark calc 1.4–2.1 s; emergency answers instant on the server (4–8 s in the browser test incl. queueing). Tests 116 passed, intents 10/10.

## 2026-12-04 (night): Aditya, with Claude Code: photos/PDFs, guardrails, infographic answers (branch `aditya/multimodal-ui`)

- **Documents:** camera photo, image or PDF upload. Text via pypdf; scanned PDFs rendered (pypdfium2) and OCR'd; photos OCR'd locally with RapidOCR (pip-only, CPU, open weights; installing Tesseract system-wide was not allowed). Tilt correction rebuilds table rows. Bills are parsed and **re-calculated**: both sample bills and a tilted, blurred photo match to the centime.
- **Privacy:** names (incl. unlabelled), insurance numbers, addresses, AHV numbers removed before the model; UI asks for synthetic bills only; nothing stored. Needs team confirmation (camera/OCR was out of scope in the handoff).
- **Guardrails:** off-topic (keywords, then an 8B yes/no check), prompt injection, medical advice → polite refusal + on-topic suggestions; unrelated documents (e.g. a restaurant receipt) refused.
- **Graphical answers:** sketchnote infographic on top (Apertus 8B designs the JSON in ~1.3 s in parallel with the 70B text; calculations/bills drawn from the calculator), then a card with intent badge, cost-split bar, numbered steps, Selbstbehalt cap meter, bill table with ✓ check, source cards; 3 follow-up buttons (self-contained questions); "Selbst rechnen" sliders with a live infographic.
- **Measured in Edge at phone size:** calculation 4.1 s, explanation 4.9 s, photo of a bill 14.8 s (OCR + answer). Tests 91 passed, intents 10/10.
- **Open:** no conversation memory yet (follow-ups are full questions); OCR quality on real phone photos untested; deploy to the Space after review.
## 2026-12-04: Jiaqi, with Claude Code: conversation memory + state-aware calculation (branch `yu`)

Workstream A from [JIAQI_CLAUDE.md](../JIAQI_CLAUDE.md) (proposed in issue #1; team allocation pending).

- **New `conversation.py`:** per-session state (bill, franchise, franchise already paid this year,
  adult/child) carried across turns, plus the last 3 exchanges as chat history for Apertus. Bare replies
  ("300 Franken", "dreihundert Stutz") fill the value the bot asked for; "und wenn die Rechnung 2000
  wäre?" keeps the franchise; "schon 150 bezahlt" / "Franchise bereits erreicht" set prior use.
- **Clarify → answer (cases 4 and 8):** the bot asks for exactly one missing thing at a time
  (bill + franchise, then — for the user's own bill only — how much of the franchise is already paid).
  "Weiss nicht" → calculation with the assumption "nothing paid yet" stated in the answer.
  Hypothetical examples (case 2, 9) are calculated at once, no extra question.
- **CODEX-002 gaps fixed:** gap 1 "franchise 300 already fully paid, bill 1000" → CHF 100 (was 370);
  gap 2 "Muss ich die selber bezahlen?" → clarify; equal franchise and bill (300/300) now calculates;
  gap 3 capped Selbstbehalt step names both the nominal 10 % and the amount actually due.
- **Privacy:** state lives only in memory (Gradio `gr.State`), never on disk; personal-data turns are not
  added to history or slots and are blanked in the chat view; recommendation requests stay stateless.
- **UI:** chat view (`gr.Chatbot`), "Neues Gespräch" button, a "Gemerkt in diesem Gespräch" line so the
  user sees (and can correct) the remembered numbers. **CLI:** `uv run css-voicebot chat`.
- **Measured:** tests 80 passed (20 new in `tests/test_conversation.py`), intents 10/10. Offline only:
  Apertus answers with history not yet read live (no key in this environment).
- **Open:** run `eval --answers` and a live chat with the key; reconcile with `aditya/multimodal-ui`
  (both touch `pipeline.prepare` and `app.py`); editable transcript (CODEX-002 gap 4) is not part of this.

## 2026-12-04 (evening): Aditya, with Claude Code: Apertus 70B, mixed languages, spoken numbers

- **Model:** switched to `apertus-v1-5-70b` (config, `.env.example`, Space deploy). Measured on the same prompt: 8B first token 0.1–0.3 s / total 0.8–1.0 s; 70B first token 0.1–0.2 s / total 7.5 s for ~5× longer answers. Added a ~120-word limit: 70B now 1.7–5 s total.
- **Mixed languages** (reported by a teammate: a German+French question was answered only in French): new `detect_langs()` (function-word counts incl. Swiss German); answer in the main language + short summary in the second; personal-data hand-over in both languages.
- **Spoken numbers:** `numbers.py` converts German, Swiss German and French number words ("dreihundert", "drüühundert Franke", "tuusig Stutz", "deux mille cinq cents") to digits; Swiss German "Rächnig" and "Stutz" recognised.
- **Measured live (70B):** mixed de/fr question → French answer + German summary (4.9 s); "dreihundert … eintausend Franken" → 370/630 (3.0 s); French question → French (1.7 s). Tests 60 passed, intents 10/10.
- **Open:** no mixed-language *recording* to test speech recognition on; Italian number words not covered.

## 2026-12-04: Aditya, with Claude Code: project setup, voicebot, live-demo path

**Knowledge base (scraper, curation)**
- Wrote `bag-scraper`: polite crawler (1 req/s, robots.txt, HTTP cache) for bag.admin.ch, ch.ch, priminfo, kvg.org, om-kv.ch (ombudsman), css.ch, ahv-iv.ch, plus KVG/KVV/KLV law texts from Fedlex (one source per article) and the challenge's synthetic bills.
- Crawl of 2026-12-04 (de/fr/it, 0 errors): bag 556 pages + 4,419 PDFs, css 563 + 729, kvg 149 + 352, priminfo 63 + 65, chch 54, ombudsman 18 + 21, fedlex 1,381 articles, ahviv 2 pages.
- Curation (`curation.py`): the raw crawl gave ~172k chunks, 95 % from irrelevant BAG PDFs (drug lists, tariffs, consultations). Kept consumer pages + an allow-list of consumer PDFs → **11,404 chunks**. Retrieval on the test cases went from 7/12 to **12/12**.
- 27 hand-written answers (`scraper/curated/answers_{de,fr}.md`), each citing the official sources it summarises; labelled "Kuratierte Erklärung" in citations.
- `publish` step copies the build into the committed `knowledge/` folder.

**Voicebot (`src/css_voicebot/`)**
- uv workspace with the template layout kept; CLI `css-voicebot` (ask, voice, calc, eval, asr-eval, ui, qr, check).
- Rule-based intent router, exact cost-sharing calculator (tests for Anna, Lea, Q2/Q9, annual cap, children), BM25 retrieval with intent/language query hints, Apertus client with streaming.
- Gradio phone UI: microphone or text, streamed answers, example questions, request queue, audio files deleted after ~10 min, `--share` public link + QR code (`demo_qr.png`).
- Speech: Whisper `large-v3-turbo` (local) and ElevenLabs Scribe (API), switchable via `ASR_BACKEND`.

**Measured (10 test recordings)**

| | Intents after ASR | Mean WER* | Latency / question |
| --- | --- | --- | --- |
| ElevenLabs Scribe | 10/10 | 30.1 % | 1.3–2.4 s |
| Whisper large-v3-turbo (CPU int8) | 10/10 | 20.9 % | ~19 s |

\*Against the Standard German/French wording in `data_description.md`; speakers paraphrase in dialect,
and Scribe writes dialect literally ("Mini Franchise han i ja scho ereckt"), so WER overstates its errors.

End to end with Apertus 8B: correct calculation (370/630) with steps, assumptions and source; neutral
answer without recommendation; one clarifying question for vague requests; French answered in French.

**Bugs found and fixed:** `1.000 Franken` parsed as CHF 1; French questions answered in German;
duplicate sources; a wrong franchise rule in a clarify answer; PyAV 19 incompatibility; CPU fallback
when CUDA DLLs are missing.

**Still open from this work:** tasks 1–5 above.

## 2026-12-04: Sooraj + Codex — CSS-only guardrail review branch

- User explicitly authorized architecture, code, tests and branch publication; no merge/deployment authorized.
- Branch `codex/sooraj-css-guardrails` from main `52f6c0b`. Architecture and limitations: `docs/GUARDRAIL_ARCHITECTURE.md`; coordination: `SOORAJ_CODEX.md` CODEX-004.
- Added normalized jailbreak/unrelated-task screening, fail-closed full-request Apertus scope classification, document/retrieval injection checks, trusted-policy separation and buffered output validation for answers and infographics. Existing calculator and safety routes retained. No application dependency changes.
- Verification: **154 tests passed**, including **39 new guardrail regressions**, full suite with localhost access (11.77 s). Initial sandbox run could not reach scraper localhost fixtures; rerun passed. One optional PySocks dependency warning. New-module/test Ruff checks and git diff whitespace checks passed.
- `css-voicebot eval`: **10/10 intent labels**. `eval --answers` inspected in **offline** mode: Q2/Q9 retain 370/630 and account requests use fixed handover. Existing offline clarify text is German even for French and asks multiple slots; this is not a live V1–V6 pass.
- Live Apertus/ASR and extra guard latency **not verified**: no configured key in this worktree. Pattern/classifier false positives and novel bypasses remain possible. Generated citation IDs/URLs checked, not full entailment or numeric correctness.
- Before merge: Aditya/Jiaqi reconcile pipeline changes with `yu`, run approved live adversarial/official cases, inspect all generated answers and benchmark latency. Token streaming now waits for output validation. Main unchanged.