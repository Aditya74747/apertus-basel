# Technical report — `project name`, `team name`

> **Draft (2026-12-05).** Written from the code and measurements in the repository. Team, demo link and the
> final numbers must be filled in before export as `TeamName_Report.pdf` (≤ 6 pages).

- **Challenge partner:** CSS
- **Challenge:** Voicebot for Swiss Health Insurance Customers
- **Event:** On-site Basel
- **Team:** `team name` — `member`, `member`, `member`
- **Demo:** `link to video`

## 1. Summary

People rarely understand how the **franchise** (deductible) and the **Selbstbehalt** (10 % co-payment,
capped at CHF 700 / 350 per year) split a medical bill. We built a voice and chat assistant that answers such
questions in Swiss German, German, French, Italian and English.
- Every answer is based on official sources (federal law, BAG, admin.ch, ch.ch, CSS), and the sources are shown.
- Amounts are calculated in code, never by the language model.
- Apertus v1.5 explains the result in plain words and keeps the conversation going.
- A layered safety design runs first and handles emergencies, medical questions, personal data, prompt
  injection and requests for recommendations before the model is used.
- On 61 live test questions (official cases, ordinary questions, attacks, safety, languages, multi-turn
  flows) 59/61 passed in the last full run, and both misses were fixed afterwards. All 10 official cases
  and all attacks are handled correctly.

## 2. Architecture

```
voice / text / photo
   │  speech-to-text (ElevenLabs Scribe or local Whisper)      photo: local OCR + redaction
   ▼
guardrails (local rules, then Apertus classifier)  ──► fixed answers: emergency, medical, personal data, off-topic
   ▼
intent router (explain / calculate / clarify / recommendation / personal data) + conversation slots
   ▼
calculator.py (franchise, Selbstbehalt, cap)   +   BM25 retrieval over the knowledge base (in-process)
   ▼
Apertus v1.5 70B answer (system rules, key facts, style, task, sources, answer language)
   ▼
output checks: local (links, citations, code, personal data) + Apertus answer check (fails closed)
   ▼
answer with sources, cost bar, steps; optional summary picture and spoken answer
```

Code: `src/css_voicebot/` (`pipeline.py`, `guardrails.py`, `scope_policy.py`, `conversation.py`,
`calculator.py`, `web.py`). Details: `docs/architecture.md`, `docs/GUARDRAIL_ARCHITECTURE.md`.

### Target architecture (mandatory)

The project is deployable **on-premise (a)** and **air-gapped (b)**, and also in a **sovereign Swiss cloud (c)**:
- It ships as one container image (`Dockerfile`), with the knowledge base built in.
- It has no database, no vector store, no CDN and no analytics.
- Every external endpoint is an environment variable.
- In the sovereign configuration all of them point inside the operator's network:
  - Apertus served with vLLM from the open weights (`LLM_BASE_URL`);
  - Whisper for speech (`ASR_BACKEND=whisper`);
  - no ElevenLabs key.

CSS has said it plans to run the assistant in its Azure tenant. `docs/azure-deployment-security.md` describes
that setup: private endpoints, no outbound traffic, Key Vault, and what remains before production.

**External dependencies**

| | Build time | Runtime (hackathon demo) | Runtime (sovereign) |
| --- | --- | --- | --- |
| Python packages (PyPI), base image | yes | – | – |
| Knowledge base crawl (public sites) | yes, once | – | – |
| Apertus | – | Keera gateway (CSCS, Lugano): question, retrieved sources, last turns | own vLLM endpoint |
| Speech-to-text | – | ElevenLabs Scribe (partner perk): the audio | local faster-whisper `large-v3-turbo` |
| Text-to-speech | – | ElevenLabs: the answer text only | off |
| OCR | – | local (RapidOCR) | local |

No personal identifiers are sent to any service: they are detected locally and refused or removed first (§4).

## 3. Use of Apertus

- **Models:** `apertus-v1-5-70b` for answers and safety checks. `apertus-v1-5-8b` is supported as a faster
  alternative (`LLM_NAME`, `GUARD_MODEL`, `VISUAL_MODEL`).
- **How it is used:** inference, in four roles.
  1. **Answer:** explains retrieved sources and computed steps in the user's language.
  2. **Scope classifier:** one word: insurance / medical / crisis / other. Sees the previous answer, so short
     replies are judged in context.
  3. **Answer check:** OK or VIOLATION before display. Uses eight worked examples, temperature 0, and fails
     closed.
  4. **Summary picture:** returns JSON for an infographic. The code draws it, so no numbers are invented.
- **Where it runs:** Keera gateway (OpenAI-compatible) during the hackathon; any OpenAI-compatible server in
  production.
- **Prompts** (`pipeline.py`, `scraper/src/bag_scraper/retrieve.py`):
  - a shared rule set (sources only, no recommendation, no medical advice);
  - `KEY_FACTS` (franchise tiers, caps, treatment date);
  - `STYLE` (conversational, about 90 words, polite form, citations at sentence end, never "wir" for the
    insurer);
  - a task per intent;
  - a strict answer-language line placed last.
- **Why 70B:** it followed the answer language better than the 8B, and it was the more accurate answer
  checker (8B: 3/30 violations missed; 70B: 0/30). No thinking variants are used, because arithmetic is in
  code.
- No fine-tuning.

## 4. Data

- **Knowledge base** (`knowledge/`):
  - 11,404 chunks from 2,477 public sources in de / fr / it: Fedlex (KVG/KVV), BAG, admin.ch, ch.ch,
    priminfo, kvg.org, AHV/IV, the ombudsman, CSS.
  - Crawled and curated by `scraper/`. Drug lists, tariffs and supplementary-insurance terms were removed
    (`knowledge/curation.md`).
  - Hand-written answers for the challenge topics are labelled *curated* and cite the official sources they
    summarise.
  - Sources: public web pages of authorities and CSS; each chunk keeps its URL and date. `licence /
    redistribution: to confirm`.
- **Test data:** the organisers' 10 audio questions and synthetic bills (`data/`).
- **Personal data:** none is collected or stored.
  - Insurance and AHV numbers, names, e-mail addresses and IBANs are detected locally and refused.
  - Personal health details in a question are removed before retrieval and the model, and the user is told.
  - Photos are read by local OCR and redacted, and nothing is kept.
  - Conversations live in memory for at most 30 minutes.
  - Audio is deleted after transcription.
- No human-subject data was collected.

## 5. Limitations

- **Intent routing is rule-based.** It is tuned to the 10 known questions; paraphrases can land in the wrong
  intent. A paraphrase set and an Apertus intent classifier are the next steps.
- **Each answer needs three model calls** (classifier, answer, check) and is shown only after the check:
  about 2–8 s, median 4.3 s, with no token streaming.
- **The guardrails are tested, but not exhaustively.** 11 attacks, 5 safety cases and 51 checker texts were
  tested. Local patterns cannot recognise every unlabelled name; the model checks are probabilistic (run at
  temperature 0).
- **Knowledge gaps:** some niche topics (e.g. glasses for adults) are answered imprecisely; the knowledge
  base has not been reviewed by CSS.
- **Speech:** word error rates per dialect are not yet measured on exact transcripts (`asr-eval` exists).
- **Production gaps:**
  - Sessions are in process memory (several replicas need sticky sessions or Redis).
  - No authentication or rate limiting.
  - No formal data-protection assessment or penetration test.

## 6. Reproducibility

```bash
uv sync --extra ui --extra voice
cp .env.example .env          # LLM_NAME, LLM_BASE_URL, LLM_API_KEY (+ ELEVENLABS_API_KEY optional)
uv run pytest                 # 286 passed (offline, models mocked)
uv run css-voicebot eval      # intent routing on the 10 cases: 10/10
uv run python eval/live_eval.py   # 61 live questions -> eval/live_eval_last.json
uv run css-voicebot web       # demo portal on http://localhost:7860 (add --share for a public link + QR)
```

- **Hardware:** a laptop (Windows 10, CPU) for the app; the model on the Keera gateway.
- **Determinism:**
  - The answer model runs with a low temperature, so its answers vary slightly between runs.
  - The safety checks run at temperature 0.
- **Commit:** `exact commit hash`.

## License

Creative Commons Attribution 4.0 (CC-BY-4.0). All HackApertus projects are open-sourced.

## References

- Swiss AI Initiative, Apertus v1.5 model card.
- KVG (SR 832.10) Art. 64, KVV (SR 832.102) Art. 103: franchise and Selbstbehalt.
- BAG, priminfo.admin.ch: premiums and franchise options.
