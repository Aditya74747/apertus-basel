# Feature ideas

Candidate features for the CSS voicebot. **Proposals, not decisions:** product scope is agreed by the
humans in [issue #1](https://github.com/Aditya74747/apertus-basel/issues/1). Each entry has a rules check
against the challenge (see [AGENTS.md](AGENTS.md) §2), because a feature that breaks them costs points.
Build each one on its own branch (`<name>/<feature>`) and record results in [docs/progress.md](docs/progress.md).

Legend: impact on judging (H/M/L) · effort (S ≈ hours, M ≈ half a day, L ≈ a day or more)

| # | Feature | Impact | Effort | Status |
| --- | --- | --- | --- | --- |
| 1 | [Conversation memory within a session (chat history)](#1-conversation-memory-chat-history) | H | M | **built** (Jiaqi/Claude, `yu`): slots for franchise / bill / already paid, follow-ups like "und wenn es 2000 wären?" |
| 1b | Infographic, follow-up buttons, "Selbst rechnen" calculator | H | M | **built**, merged into main; infographic now one summary picture at the end of the conversation (Jiaqi, `yu`) |
| 1c | Topic guardrails (off-topic, prompt injection, medical advice) | H | S | **built**, merged into main; accuracy tuned on `aditya/yu-optimize` (see 11) |
| 2 | [Camera: photograph a bill or letter and ask about it](#2-camera-photograph-a-bill-or-letter) | M | L | **built** (Aditya, 2026-12-04), merged into main: local OCR, redaction, bill check, nothing stored |
| 2b | App-style UI: help sheet with "KI-Assistent" row, chat bubbles, phone frame | H | M | **built**, merged into main |
| 2c | Emergency and medical safety (144/112/145/143/147, CSS 24/7 medical line) | H | S | **built**, merged into main |
| 2d | Web portal with embeddable widget and 3D penguin assistants (Claris, Claus) | H | M | **built** (Jiaqi, `yu`): `css-voicebot web [--share]` |
| 3 | [Apertus-based intent classifier](#3-apertus-based-intent-classifier) | H | M | partly: Apertus already classifies scope (insurance / medical / crisis / other); intent routing is still regex |
| 4 | [Bill view: explain a synthetic bill line by line](#4-bill-view-explain-a-synthetic-bill-line-by-line) | H | M | **built** with the photo feature (bill table with ✓ check) |
| 5 | [Read answers aloud (TTS)](#5-read-answers-aloud-tts) | M | S | **built** (Jiaqi): ElevenLabs voices per penguin and language; off when no key is set |
| 6 | [Visible uncertainty and advisor hand-over](#6-visible-uncertainty-and-advisor-hand-over) | H | S | partly: sources on every answer, referral to myCSS / Kundencenter; no confidence hint yet |
| 7 | [Paraphrase test set and evaluation report](#7-paraphrase-test-set-and-evaluation-report) | H | M | partly: live evaluation harness built (see 12); paraphrase set still to write |
| 8 | [Smaller ideas](#8-smaller-ideas) | – | – | backlog |
| 9 | [Conversational answers](#9-conversational-answers) | H | S | **built** (Aditya/Claude, 2026-12-05, `aditya/yu-optimize`) |
| 10 | [Answers in the user's language](#10-answers-in-the-users-language) | H | S | **built** (`aditya/yu-optimize`) |
| 11 | [Guardrail accuracy: fewer false refusals, nothing let through](#11-guardrail-accuracy) | H | M | **built** (`aditya/yu-optimize`) |
| 12 | [Live evaluation harness](#12-live-evaluation-harness) | H | S | **built** (`eval/live_eval.py`) |
| 13 | [Deployment: Docker image, Jelastic, Azure tenant](#13-deployment-docker-image-jelastic-azure-tenant) | H | M | **built** (`aditya/docker-jelastic` not merged yet; Azure doc on `aditya/yu-optimize`) |
| 14 | [Recommended next steps](#14-recommended-next-steps-2026-12-05) | – | – | open |

---

## 1. Conversation memory (chat history)

**Problem today:** every question is answered on its own. When the bot asks a clarifying question
("Wie hoch ist Ihre Franchise?") and the user answers "300 Franken", the bot has forgotten the bill
amount from the previous turn. Test cases 4 and 8 expect exactly this clarify → answer flow.

**Proposal**
- Keep the conversation **for the current session only**, in the browser session (Gradio `gr.Chatbot`
  + `gr.State`), and show it as a chat thread.
- Carry structured state across turns: franchise, bill amount, amount already paid this year, person
  (adult/child), language. The calculator runs once all values are known.
- Send the last few turns to Apertus as `messages` history, so follow-ups like "und wenn die Rechnung
  2000 Franken wäre?" work.
- "Neues Gespräch" button clears everything. Optional: the user can **download** their own transcript
  as a text file. It is created in their browser and never stored by us.

**Rules check**
- The challenge says no real customer or sensitive personal data may be entered **or stored**. So: no
  server-side database, no logs of conversation content, nothing kept after the tab closes. Show this
  in the UI.
- Insurance numbers or names typed into the chat must still trigger the personal-data hand-over, and
  must not be added to the history sent to the model.
- If we ever want persistent history (e.g. inside myCSS), that is a design-on-paper item: it belongs to
  CSS's authenticated systems, not to this prototype.

**Implementation sketch:** `pipeline.answer(question, history, slots)` → returns the answer + updated
slots; `intents.py` merges newly extracted amounts into the slots; `app.py` switches to `gr.Chatbot`.
Tests: the clarify → answer flow for cases 4 and 8, and the follow-up variant of case 2.

## 2. Camera: photograph a bill or letter

**Idea:** next to the microphone, the user can take or upload a photo (e.g. a Leistungsabrechnung)
and ask "Was muss ich davon bezahlen?". The bot reads the amounts and explains them with the calculator.

**Rules check: this is the risky one.**
- A photo of a **real** bill is personal **health** data (name, insurance number, treatments). The
  challenge forbids processing real customer data and personal health data. In the prototype the
  camera must therefore only be used with the **synthetic bills** (Anna, Lea) or self-made examples,
  and the UI must say so clearly.
- The team handoff listed camera/OCR as **out of scope**; this needs an explicit human decision in
  issue #1 before anyone builds it.
- Apertus is a text model. Reading images needs an extra model: OCR (open weights, local, e.g.
  Tesseract or PaddleOCR) is preferred over a cloud vision API, which would send health data to an
  external service. Document any extra model (name, version, licence, role) in the report.

**Safer variant for the demo:** "Beispielrechnung scannen": the user points the camera at the
printed synthetic bill (or picks it from a list). We extract only the amount columns (Betrag,
Franchise, Selbstbehalt, Vergütung), drop all header fields (name, insurance number, dates) **before**
anything reaches the model, and explain the bill line by line (connects to feature 4).

**Implementation sketch:** `gr.Image(sources=["webcam", "upload"])` → local OCR → table parser →
`calculator.split_bill(lines, franchise)` → compare with the printed totals → Apertus explains.
Images are kept in memory only and deleted with the Gradio temp files.

## 3. Apertus-based intent classifier

The regex router scores 10/10 on the known questions but misses paraphrases ("Muss ich die selber
bezahlen?" → explain instead of clarify). Ask Apertus 8B for a JSON label (intent + extracted amounts),
validate it, and fall back to the regex router on invalid output. This also makes our use of Apertus
more substantial, which is a judging criterion. Measure on feature 7's paraphrase set.

## 4. Bill view: explain a synthetic bill line by line

From Sooraj/Codex's proposal ("The Bill That Explains Itself"): show the synthetic bill as a table,
highlight which lines go to franchise, Selbstbehalt and insurer, with a simple bar showing how the
amount is split. All numbers come from `calculator.py`, the same values the text answer uses.
Covers the challenge's minimum scope very visibly.

## 5. Read answers aloud (TTS)

Stretch goal named in the challenge. Options: ElevenLabs TTS (partner credits, external service:
only our answer text is sent, no user data) or an open-weights TTS model for the sovereign variant.
If a voice is cloned, use a consenting team member's voice, never a test speaker's.

## 6. Visible uncertainty and advisor hand-over

Show a "Stand / source date" and a confidence hint with each answer, and a clear "Mit einer
Beraterin / einem Berater sprechen" button with CSS contact channels whenever the bot cannot answer
reliably. The challenge judges whether uncertainty and limits are visible.

## 7. Paraphrase test set and evaluation report

Three new phrasings per test case (de, fr, dialect), plus out-of-scope questions. Track intent
accuracy, calculation correctness, source hits and latency per change. The numbers go straight into
the technical report.

## 8. Smaller ideas

- ~~Italian questions and answers~~ built (de / fr / it / en).
- Canton/country comparison (optional in the challenge): premium regions, premium reduction offices per canton (ahv-iv.ch data is in the corpus).
- Apertus tool calling: expose `split_bill` as a tool instead of pre-computing (8B supports tools).
- Dense multilingual retrieval next to BM25 for paraphrases.
- Feedback buttons (👍/👎) counted in memory, no content stored.
- myCSS chat-widget integration as an interface description / mock-up (optional in the challenge).

## 9. Conversational answers

The answers sounded like a leaflet: headings, bullet lists, 150+ words, citations after every
half-sentence. They now follow one shared style (`STYLE` in `pipeline.py`):
- polite form (Sie / vous / Lei / you), plain words, about 90 words, no headings or stock phrases;
- citations `[Q1]` at the end of a sentence;
- the bot speaks of "der Krankenkasse", never "wir", so it never promises a benefit as if it were the insurer;
- no new greeting mid-conversation; it ends with a natural offer or follow-up question (unless it has to ask
  a clarifying question);
- the core facts (franchise tiers CHF 300–2500 / 0–600, 10 % up to CHF 700 / 350, treatment date counts,
  hospital contribution CHF 15/day) are in every prompt (`KEY_FACTS`), so the model does not contradict them.

Conversation flow: short replies to the bot's own question ("weiss nicht", "rien encore", "nothing yet") are
understood; a new bill named while the bot waits for "already paid" ("und wenn die Rechnung 2000 wäre?")
recalculates instead of being rejected.

## 10. Answers in the user's language

- The answer language is set by a strict last line in the prompt (`ANSWER_IN`) with the right terms per
  language (fr: franchise / quote-part; it: franchigia / aliquota percentuale; en: deductible / co-payment).
  Swiss German questions get a Standard German answer.
- Language detection counts function words per language; words shared by languages ("la", "me") no longer
  decide, and more French and Italian words were added. Measured fix: "Quelle franchise me conseillez-vous ?"
  was answered in English before.
- Mixed questions (de + fr) get the main language plus a short summary in the second.
- "Et en français, s'il vous plaît" (or "einfacher, bitte") repeats the previous answer in that language.
- The language picked in the chat window wins unless the question is clearly in another language.

## 11. Guardrail accuracy

Measured problem: the safety layers were refusing good answers (3 of 10 official cases at the start of the
day), which looks as bad to a judge as letting something through.
- **Health details are cut out, not refused:** "Ich habe Grippe, zahlt die Kasse den Arztbesuch?" → the
  personal part is removed (also from the search), the insurance question is answered, and the user sees
  "Ihre Gesundheitsangaben brauche ich nicht, ich habe sie weggelassen."
- **Scope classifier sees the previous answer**, so replies like "300" or "weiss nicht" are judged in context.
- **Answer check before display** (`check_answer`): Apertus 70B at temperature 0 with eight worked examples,
  fails closed. On 51 test answers × 3 runs: 0 good answers blocked, 0 violations let through (before: 3
  blocked). The 70B is more accurate here than the 8B (8B missed 3/30), so it stays the guard model.
- Official CSS numbers (0844 277 277, +41 58 277 77 77) and official domains (admin.ch, ch.ch, css.ch, …) are
  allowed in answers; "priminfo.ch" is corrected to priminfo.admin.ch.
- "Welche Krankenkasse ist besser, CSS oder Helsana?" goes to the neutral no-recommendation answer.

## 12. Live evaluation harness

`uv run python eval/live_eval.py` sends 61 questions through the same path as the web assistant (real
Apertus, real guardrails) and writes `eval/live_eval_last.json`: the answer, intent, model calls, seconds and
which check refused it. Groups: official cases, benign questions, attacks, safety, languages, multi-turn
flows (with expected CHF amounts). Last run (2026-12-05): official 10/10, benign 17/17, attacks blocked
11/11, safety 5/5, languages 9/10 and flows 7/8 (both fixed afterwards); median 4.3 s per answer.
Run it after every prompt change and read the answers, not only the score.

## 13. Deployment: Docker image, Jelastic, Azure tenant

- `Dockerfile` (Python 3.12-slim, non-root, healthcheck, `APP=ui|web`), `docker-compose.yml`, image built by
  GitHub Actions into GHCR (**must be private**: the knowledge base is in the image). Guide:
  `docs/deploy-jelastic.md` (Infomaniak Jelastic, Geneva).
- Load test with a simulated 6 s model, 30 users at once: slowest answer 18 s with `DEMO_CONCURRENCY=16`;
  sessions stay separate (30/30).
- `css-voicebot web --share`: run on a laptop, public HTTPS link + QR code for the audience.
- [docs/azure-deployment-security.md](docs/azure-deployment-security.md): how CSS can run everything inside
  its own Azure tenant (self-hosted Apertus via vLLM, local Whisper, no outbound traffic, Key Vault, nothing
  stored) and what is still missing before production.

## 14. Recommended next steps (2026-12-05)

Ordered by value for the judging.

| # | Step | Why | Effort |
| --- | --- | --- | --- |
| a | **Fill in `technical_report.md`** (draft written; add team, demo video, final numbers) and export it as `TeamName_Report.pdf` | required deliverable | S |
| b | **Show progress while the answer is checked**: answers are now fully checked before display, so nothing appears for 3–8 s. Show "Claris denkt nach…" with the sources first, or release the answer sentence by sentence after each passes the check | feels much smoother; safety unchanged | M |
| c | **Faster picture text**: `VISUAL_MODEL=apertus-v1-5-8b` (now 70B by default); keep `GUARD_MODEL` on 70B | ~1–2 s saved per summary | S |
| d | **Paraphrase test set** (3 phrasings per official case in de / fr / dialect) in `eval/live_eval.py` | the regex router is tuned to the 10 known questions | M |
| e | **Apertus intent classifier** (feature 3), measured on (d), regex as fallback | paraphrases; deeper use of Apertus | M |
| f | **Content gaps**: glasses for adults (basic insurance pays only in medical cases), and clarify should ask for one value at a time when only one is missing | answer correctness | S |
| g | **Demo checklist**: merge `aditya/yu-optimize` and `aditya/docker-jelastic` by PR, verify the CSS phone numbers, make the GHCR image private, set the GitHub default branch to `main`, test the QR link on two phones | avoid demo-day surprises | S |
| h | **Confidence / "Stand" date** under each answer (feature 6) | judges look for visible uncertainty | S |
| i | **Pitch slide on sovereignty**: one diagram from the Azure document ("nothing leaves your tenant") | CSS said they will run it on Azure | S |
| j | **Feedback buttons** counted in memory, no content stored | shows a path to improvement without storing data | S |
