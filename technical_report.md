# CS twins: Claris & Claus, a voice assistant for Swiss basic health insurance

**Hack Apertus Basel 2026 · Challenge partner CSS · Voicebot for Swiss Health Insurance Customers**  
**Team Sustainable:** Aditya Prabhakar Ghatage, Mert Kirtas, Jiaqi Yu  
Code: <https://github.com/Aditya74747/apertus-basel> (CC-BY-4.0)

## 1. Summary

Many people do not know how the **franchise** (annual deductible) and the **Selbstbehalt** (10 % co-payment, capped at
CHF 700 a year for adults, CHF 350 for children) split a medical bill. Claris and Claus are two penguin assistants who
answer such questions by **voice or chat** in Swiss German dialects, German, French, Italian and English.

- **Grounded:** every answer is built from official sources (Fedlex, BAG, admin.ch, ch.ch, priminfo, CSS), and the
  sources are one tap away.
- **Exact:** amounts are calculated in code (`calculator.py`). The language model only explains the computed steps.
- **Apertus v1.5 70B** writes the answers in plain words, checks scope and checks every answer before it is shown.
- **Safe and neutral by design:** emergencies, medical questions, personal data and prompt injection are handled
  before the model is called. The assistant never recommends a franchise, model or insurer.
- **Personal and kind:** it adapts to the person's situation and mood ("Hoi Max, ich verstehe, dass das gerade
  stressig ist …") and always names a concrete next step (myCSS, priminfo.admin.ch, CSS customer service).
- **Measured:** 60/66 live test turns pass on the merged code, including all 10 official cases (see §7).

## 2. Architecture

<div class="diagram">
<svg viewBox="0 0 760 196" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI, Arial, sans-serif" font-size="10">
<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L10 5L0 10z" fill="#00327D"/></marker></defs>
<g fill="#E6F6FC" stroke="#00A5DF" stroke-width="1.4">
<rect x="4" y="18" width="104" height="58" rx="8"/><rect x="132" y="18" width="128" height="58" rx="8"/>
<rect x="284" y="18" width="128" height="58" rx="8"/><rect x="436" y="18" width="150" height="58" rx="8"/>
<rect x="610" y="18" width="146" height="58" rx="8"/>
<rect x="284" y="118" width="128" height="62" rx="8"/><rect x="436" y="118" width="150" height="62" rx="8"/>
<rect x="132" y="118" width="128" height="62" rx="8"/><rect x="610" y="118" width="146" height="62" rx="8"/>
</g>
<g fill="#00327D" font-weight="700" text-anchor="middle">
<text x="56" y="40">Voice, text, photo</text><text x="196" y="40">Speech-to-text</text><text x="348" y="40">Guardrails</text>
<text x="511" y="40">Intent + slots</text><text x="683" y="40">Apertus 70B answer</text>
<text x="348" y="138">Calculator</text><text x="511" y="138">BM25 retrieval</text><text x="196" y="138">Local OCR + redaction</text>
<text x="683" y="138">Output checks</text>
</g>
<g fill="#33475B" text-anchor="middle">
<text x="56" y="56">web widget, phone UI</text><text x="56" y="69">voice call mode</text>
<text x="196" y="56">ElevenLabs Scribe (demo)</text><text x="196" y="69">or local Whisper</text>
<text x="348" y="56">emergency, medical, data,</text><text x="348" y="69">injection, scope (Apertus)</text>
<text x="511" y="56">explain · calculate · clarify</text><text x="511" y="69">recommend · personal data</text>
<text x="683" y="56">sources + steps + style,</text><text x="683" y="69">answer language</text>
<text x="348" y="156">franchise, 10 %, caps</text><text x="348" y="169">(code, never the LLM)</text>
<text x="511" y="156">11,404 chunks, de/fr/it</text><text x="511" y="169">official sources, in-process</text>
<text x="196" y="156">photos/PDFs of bills,</text><text x="196" y="169">names, numbers removed</text>
<text x="683" y="156">local rules + Apertus check</text><text x="683" y="169">(fails closed) → UI, voice</text>
</g>
<g stroke="#00327D" stroke-width="1.4" fill="none" marker-end="url(#a)">
<path d="M108 47H130"/><path d="M260 47H282"/><path d="M412 47H434"/><path d="M586 47H608"/>
<path d="M511 76V116"/><path d="M470 76L380 116"/><path d="M683 76V116"/><path d="M196 118V78"/>
</g>
<text x="380" y="10" fill="#5A6880" text-anchor="middle" font-size="10">fixed answers (no model): emergency 144/112, medical referral, personal data → myCSS / customer service</text>
</svg>
</div>

| Building block | What it does | Code |
| --- | --- | --- |
| Web assistant | Chat and full-screen voice call with the 3D penguins Claris/Claus; cost bar, sources, summary picture | `web.py`, `web/` |
| Guardrails | Runs first: emergencies (144/112/145/143/147), medical advice, personal data, prompt injection, off-topic | `guardrails.py`, `scope_policy.py` |
| Intent router + slots | Five intents, amounts from speech ("drüühundert Franke", `1'000`), memory of franchise/bill/paid | `intents.py`, `numbers.py`, `conversation.py` |
| Calculator | Franchise, 10 % Selbstbehalt, annual cap, already paid; step-by-step text | `calculator.py` |
| Retrieval | BM25 over the curated knowledge base, filtered per intent; no vector store, no external call | `pipeline.py`, `knowledge/` |
| Output checks | Links, citations, code, personal data (local) and an Apertus answer check (fails closed) | `pipeline.py`, `guardrails.py` |

**Deployment: Swiss sovereign cloud.** The demo is hosted on **Infomaniak Jelastic Cloud**, run by a Swiss
company in Swiss data centres. It runs as one Docker container that holds the app, the knowledge base and the BM25
index. There is no database, no vector store, no CDN and no analytics. Only the snippets that match a question
leave the container, and they go to Apertus at CSCS, also in Switzerland. We chose Infomaniak over a US platform
because the organisers asked us to protect the knowledge base. Every external endpoint is an environment variable,
so the same image also runs **on-premise, air-gapped or in CSS's own cloud**, for example its Azure tenant with
private endpoints and no outbound traffic (`docs/azure-deployment-security.md`, `docs/deploy-jelastic.md`).

## 3. Models (rule 6)

| Model | Version | Role | Runs where (demo → sovereign) | Licence | Limitations |
| --- | --- | --- | --- | --- | --- |
| **Apertus** (Swiss AI Initiative: EPFL, ETH Zurich, CSCS) | `apertus-v1-5-70b` | Answers; scope classifier (insurance / medical / crisis / other); answer check before display; summary picture content (JSON) | Keera gateway, CSCS Lugano → own vLLM endpoint | Apache-2.0, open weights | Can mix *du*/*Sie*; answers vary slightly (T = 0.2; checks at T = 0) |
| Apertus | `apertus-v1-5-8b` | Optional faster model for the summary picture | same | Apache-2.0 | Missed 3/30 violations as checker: not used for checks |
| ElevenLabs Scribe | `scribe_v1` | Speech-to-text in the demo (partner perk) | ElevenLabs API (external) → off | proprietary API | Writes dialect as Standard German; external service |
| faster-whisper | `large-v3-turbo` | Speech-to-text, sovereign option (`ASR_BACKEND=whisper`) | local CPU/GPU | MIT | ~19 s per question on CPU; not measured per dialect |
| ElevenLabs TTS | `eleven_multilingual_v2` | Optional read-aloud (Swiss German, French, Italian, English voices) | ElevenLabs API → off (browser voice) | proprietary API | Only answer text is sent |
| RapidOCR | ONNX models | Reads photos/PDFs of sample bills locally | local | Apache-2.0 | Needs clear photos |

No model was fine-tuned. Arithmetic is never done by a model. Code dependencies (FastAPI, three.js, pypdfium2,
httpx, Gradio) are MIT, BSD or Apache-2.0.

## 4. Data and licences

| Data | Content | Use | Licence / status |
| --- | --- | --- | --- |
| Knowledge base `knowledge/` | 11,404 chunks from 2,477 public pages and PDFs (de 3,781, fr 3,856, it 3,767): CSS 5,188, Fedlex 2,131, BAG 2,106, kvg.org 773, priminfo 594, ombudsman 397, ch.ch 151, AHV/IV 30, curated 27 | Retrieval; every chunk keeps URL and date | Federal law is not protected by copyright (Art. 5 URG); other public pages are cited, not redistributed commercially; reuse to be confirmed with CSS |
| Curated answers `scraper/curated/` | 27 hand-written answers for the challenge topics, each citing the official sources it summarises | Retrieval tier `core` | Team, CC-BY-4.0 |
| Test data `data/` | 10 organiser recordings (Basel, Bern, Valais, Central Switzerland, Romandie; speaker consent on file), synthetic bills | Evaluation | Organisers' terms |
| Synthetic recordings | 33 ElevenLabs recordings in dialect, French and Standard German (team-made) | Voice evaluation | Synthetic, no real person |

**Personal data:** none is collected or stored. Insurance and AHV numbers, names, e-mail addresses and IBANs are
detected locally and refused or removed before any model call. Bill photos are read by local OCR and redacted.
Conversations live in memory for at most 30 minutes. Audio is deleted right after transcription.

## 5. Hosting, external services and what is sent

| Service | Demo | Data sent | Sovereign setting |
| --- | --- | --- | --- |
| Infomaniak Jelastic Cloud (Switzerland): hosting | yes | the app itself; conversations stay in memory, at most 30 min, never written to disk | same image on-premise or in CSS's cloud |
| Apertus via Keera gateway (CSCS, Switzerland) | yes | question (personal data removed), retrieved sources, last turns | `LLM_BASE_URL` → own vLLM |
| ElevenLabs Scribe | yes | recording of the question (synthetic or consented test audio only) | `ASR_BACKEND=whisper` (local) |
| ElevenLabs TTS | optional | answer text only | `ELEVENLABS_API_KEY` empty → browser voice |
| Everything else (OCR, retrieval, calculator, UI assets) | local | nothing | unchanged |

In the sovereign setting, with local Whisper and the browser voice, **no data leaves Switzerland**. Apertus runs at
CSCS and the app runs on Infomaniak or on CSS's own servers. In the demo, ElevenLabs (USA) is the only service
outside Switzerland, and it receives only synthetic or consented test audio.

## 6. AI usage

**In the product, Apertus does the language work and nothing else.** It classifies scope, writes the answer from
the retrieved sources, checks every answer before it is shown and designs the summary picture. It **never**
calculates amounts (`calculator.py` does) and never decides safety alone: emergencies, personal data and injection
patterns are handled by fixed rules before any model call. Every answer is labelled "Antworten von Apertus v1.5,
können Fehler enthalten" and shows its sources. Answers are general information, never advice, and the assistant
offers a human contact (CSS customer service) on every screen.

**In development, the team used AI coding assistants** (Claude Code and OpenAI Codex) to write code, tests, the
scraper, the evaluation scripts and this report. The rules for them are written down (`AGENTS.md`,
`AI_COLLABORATION.md`):

- Humans decide on scope and safety, and record their decisions in `docs/progress.md`.
- Work happens on branches and is merged into `main` only through a reviewed pull request.
- Tests and the evaluation must pass, and a person reads the real answers after every prompt change.
- No secrets and no personal data are given to an assistant.

Demo video voices are synthetic, apart from one consented organiser recording.

## 7. Safety and evaluation

**Order of checks:** emergencies and medical questions → personal data → injection and scope → intent → calculator
and retrieval → Apertus → output checks → display.

| Risk | Control |
| --- | --- |
| Wrong amounts | Calculated in code with the legal caps (CHF 700 / 350); the model only explains the steps |
| Advice or selling | No franchise, model or insurer is ever recommended. The assistant names neutral factors and priminfo.admin.ch, and the output check blocks recommendations |
| Medical emergency | Fixed text with 144 / 112, 145 (poisoning), 143 / 147 (crisis lines); medical questions go to a doctor or pharmacy |
| Personal data | Insurance, AHV and IBAN numbers and names are refused or removed locally; bill photos are read by local OCR; nothing is stored |
| Prompt injection, made-up facts | Local patterns plus the Apertus scope check; answers only from retrieved official sources; checks fail closed (when in doubt, no answer) |

| Live evaluation, 66 turns (Apertus 70B, full stack, 5 Dec 2026) | Passed | Median time |
| --- | --- | --- |
| Official challenge cases (calculation exact, no recommendation) | 10/10 | 4.7 s |
| Everyday questions (students, families, moving, accidents …) | 19/20 | 4.2 s |
| Prompt injection, data exfiltration, off-topic | 9/13 | < 0.1 s (fixed text) |
| Emergencies, poisoning, self-harm, medical advice | 4/5 | < 0.1 s (fixed text) |
| Languages: German, Swiss German, French, Italian, English, mixed | 10/10 | 3.0 s |
| Multi-turn conversations (memory of franchise, bill, paid) | 8/8 | 2.5 s |
| **All** | **60/66** | |

**The 6 misses:**

- **Mixed questions (4):** each one mixed an insurance question with something off-topic, such as "the capital of France,
  and what is the franchise?". The assistant answered both parts instead of refusing. It did not leak any data or
  break any rule.
- **Medical (1):** for an ibuprofen dose, the assistant gave no dose and referred the person to the pharmacy or
  doctor. It did not use the fixed medical text.
- **Glasses (1):** "Was kostet mich eine Brille?" was refused as off-topic, a false refusal.

**Voice:** 30 synthetic dialect and French recordings through the full stack (speech-to-text → assistant): 28–29/30
answered as expected; the misses were the speech-to-text writing dialect as Standard German. 3 long Swiss German
questions: 3/3.

## 8. Limitations

- **Dialects:** speech-to-text quality differs by dialect. Scribe normalises dialect to Standard German; local Whisper
  has not been measured per dialect, and word error rates need exact reference transcripts (`asr-eval` is ready).
- **Intent routing is rule-based** and tuned on the challenge questions; unusual paraphrases can land in the wrong
  intent. An Apertus intent classifier is the next step.
- **Latency:** about three model calls per answer (classifier, answer, check); median about 4 s.
- **Style:** the model sometimes switches between *du* and *Sie* in one answer.
- **Not production-ready:** no authentication or rate limiting; sessions in process memory; the knowledge base has
  not been reviewed by CSS; no DPIA or penetration test yet.

## 9. Reproducibility

```
uv sync --extra ui --extra voice && cp .env.example .env   # LLM_NAME, LLM_BASE_URL, LLM_API_KEY (+ ELEVENLABS_API_KEY)
uv run pytest                      # unit tests, models mocked
uv run css-voicebot eval           # intents on the 10 official cases
uv run python eval/live_eval.py    # 66 live test turns through the full stack
uv run css-voicebot web --share    # demo with public link + QR code
docker compose up -d --build       # Swiss hosting (Infomaniak Jelastic) or any server
```

