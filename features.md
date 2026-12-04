# Feature ideas

Candidate features for the CSS voicebot. **Proposals, not decisions:** product scope is agreed by the
humans in [issue #1](https://github.com/Aditya74747/apertus-basel/issues/1). Each entry has a rules check
against the challenge (see [AGENTS.md](AGENTS.md) §2), because a feature that breaks them costs points.
Build each one on its own branch (`<name>/<feature>`) and record results in [docs/progress.md](docs/progress.md).

Legend: impact on judging (H/M/L) · effort (S ≈ hours, M ≈ half a day, L ≈ a day or more)

| # | Feature | Impact | Effort | Status |
| --- | --- | --- | --- | --- |
| 1 | [Conversation memory within a session (chat history)](#1-conversation-memory-chat-history) | H | M | proposed (Aditya) |
| 1b | Infographic above each answer, follow-up buttons, "Selbst rechnen" calculator | H | M | **built** (branch `aditya/multimodal-ui`) |
| 1c | Topic guardrails (off-topic, prompt injection, medical advice) | H | S | **built** (branch `aditya/multimodal-ui`) |
| 2 | [Camera: photograph a bill or letter and ask about it](#2-camera-photograph-a-bill-or-letter) | M | L | **built again** (Aditya, 2026-12-04, branch `aditya/photo-feature`): local OCR, redaction, bill check, nothing stored; humorous "not from CSS" note without recommending an insurer |
| 2b | App-style UI: help sheet with "KI-Assistent" row, chat bubbles, phone frame on desktop | H | M | **built** (branch `aditya/privacy-medical-safety`) |
| 2c | Emergency and medical safety (144/112/145/143/147, CSS 24/7 medical line) | H | S | **built** (branch `aditya/privacy-medical-safety`) |
| 1 | [Conversation memory within a session (chat history)](#1-conversation-memory-chat-history) | H | M | in progress (Jiaqi/Claude, branch `yu`) |
| 2 | [Camera: photograph a bill or letter and ask about it](#2-camera-photograph-a-bill-or-letter) | M | L | proposed (Aditya); camera/OCR was out of scope in the handoff, needs team decision |
| 3 | [Apertus-based intent classifier](#3-apertus-based-intent-classifier) | H | M | open task |
| 4 | [Bill view: explain a synthetic bill line by line](#4-bill-view-explain-a-synthetic-bill-line-by-line) | H | M | proposed by Sooraj/Codex |
| 5 | [Read answers aloud (TTS)](#5-read-answers-aloud-tts) | M | S | stretch goal of the challenge |
| 6 | [Visible uncertainty and advisor hand-over](#6-visible-uncertainty-and-advisor-hand-over) | H | S | proposed |
| 7 | [Paraphrase test set and evaluation report](#7-paraphrase-test-set-and-evaluation-report) | H | M | proposed (Sooraj/Codex offered evaluation) |
| 8 | [Smaller ideas](#8-smaller-ideas) | – | – | backlog |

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

- Italian questions and answers (corpus already has `it`).
- Canton/country comparison (optional in the challenge): premium regions, premium reduction offices per canton (ahv-iv.ch data is in the corpus).
- Apertus tool calling: expose `split_bill` as a tool instead of pre-computing (8B supports tools).
- Dense multilingual retrieval next to BM25 for paraphrases.
- Feedback buttons (👍/👎) counted in memory, no content stored.
- myCSS chat-widget integration as an interface description / mock-up (optional in the challenge).
