# Architecture and data

## Repository layout

```
README.md, technical_report.md,        template files (do not rename or move)
challenge_description.md, LICENSE
data/                                  challenge data from the template: 10 voice questions (.wav/.mp3),
                                       data_description.md (expected behaviour), 2 synthetic bills (PDF)
eval/test_questions.jsonl              the 10 test cases, parsed, with intent + expected source hints
knowledge/                             the RAG knowledge base the bot uses (committed, ~50 MB):
  chunks.jsonl, chunks.core.jsonl      retrieval index (11,404 / 1,194 chunks, de/fr/it)
  sources.jsonl, corpus/<site>/*.md    every source with citation; Markdown copy per source
  curation.md, manifest.json           what was kept/dropped and why; counts
  system_prompt.md, eval/              answer rules; the test cases with expected sources
src/css_voicebot/                      the voicebot (uv package, CLI: css-voicebot)
  config.py      LLM_NAME / LLM_BASE_URL / LLM_API_KEY, RAG paths, ASR model (from .env)
  intents.py     rule-based router: explain | calculate | clarify | guardrail_recommendation | refer_personal_data
  calculator.py  Franchise -> 10 % Selbstbehalt -> annual cap (700 adults / 350 children), exact in code
  pipeline.py    question -> intent -> BM25 retrieval (+ calculation) -> Apertus -> answer + sources
  llm.py         OpenAI-compatible client for Apertus
  asr.py         speech-to-text: ElevenLabs Scribe (API) or local Whisper (faster-whisper, extra "voice")
  tts.py         read-aloud: ElevenLabs voice by language and penguin (Claris female, Claus male)
  app.py         Gradio demo with microphone, optional extra "ui"
  cli.py         ask | voice | calc | eval | asr-eval | ui | qr | check
scraper/                               bag-scraper (uv workspace member): builds the RAG corpus
  src/bag_scraper/curation.py          rules for what enters the corpus
  curated/                             hand-written answers (Markdown + sources), merged as tier core
  data/                                raw crawl + build output (git-ignored, ~7.7 GB with HTTP cache)
tests/                                 calculator + intent tests (scraper has its own tests)
docs/                                  diagrams and notes for the technical report
```

## Request flow

```
audio ──► ASR (Scribe / Whisper) ──► text ──► intent router
                                              │
            refer_personal_data ◄─────────────┤  fixed hand-over text, no retrieval, no LLM, nothing stored
                                              │
            calculate ──► calculator.py ──────┤  numbers computed in code
                                              ▼
                              BM25 over knowledge/chunks*.jsonl
                                              ▼
                 system prompt (rules + per-intent task) + [Q1..Qk] sources + calculation
                                              ▼
                                   Apertus v1.5 (LLM_BASE_URL)
                                              ▼
                               answer text + citations shown to the user
```

## The knowledge base (what the scraper produces)

`scraper/` crawls public sources politely (1 req/s, robots.txt, HTTP cache) into `scraper/data/<site>/`.
`build-rag` then curates and merges them into `scraper/data/rag/`. `publish` copies the parts the bot
needs into **`knowledge/`**, which is committed, so the bot runs right after cloning.

The raw crawl (`scraper/data/`, about 7.7 GB with the HTTP cache) is **not** committed. To refresh the
knowledge base, run the README commands; afterwards `git diff --stat knowledge/` shows what changed.

| Site key | Source | Kind | Used for |
| --- | --- | --- | --- |
| `fedlex` | KVG, KVV, KLV law texts, one chunk per article | authority | the rules (Art. 64 KVG, Art. 103 KVV ...) |
| `bag` | bag.admin.ch pages + linked PDFs | authority | official explanations |
| `chch`, `priminfo`, `kvg` | ch.ch, priminfo.admin.ch, kvg.org | authority | plain-language explanations, premium calculator |
| `ombudsman` | om-kv.ch | ombudsman | where to refer disputes |
| `ahviv` | ahv-iv.ch: cantonal premium-reduction offices, EL illness costs | authority | where to apply for premium reduction; help with cost sharing |
| `css` | css.ch | insurer | CSS processes, contact channels, myCSS |
| `provider` | the two synthetic bills (Anna, Lea) | synthetic | examples only, never a rule |
| `curated` | `scraper/curated/*.md`: 27 hand-written answers (de/fr) citing the sources above | curated | the 10 test cases in plain language |

**Crawl of 2026-12-04** (de/fr/it, 0 errors): bag 556 pages + 4,419 PDFs, css 563 + 729, kvg 149 + 352,
priminfo 63 + 65, chch 54, ombudsman 18 + 21, fedlex 1,381 articles; ahviv 2 pages (added later).

**Curation** (`scraper/src/bag_scraper/curation.py`). The raw crawl gives about 172k chunks. 95% of
them come from BAG PDFs: drug lists, tariff annexes, consultations, research reports and letters to
insurers. They buried the useful passages: hit@5 was 7/12. `build-rag` therefore keeps:

- all web pages except specialist ones (for example, BAG pages on tariffs or drug listing, kvg.org pages for insurers),
- only consumer PDFs from an allow-list: 41 of 3,623 BAG PDFs and 56 of 719 CSS PDFs,
- the law, the challenge bills and the curated answers.

The result is **11,404 chunks from 2,477 sources** (78 MB): core 1,194, extended 7,998,
background 2,181, with de/fr/it about equal. Every keep or drop decision and its reason is in
`data/rag/curation.jsonl`; the summary is in `curation.md`.

**Retrieval (BM25, top 5) on the 10 test cases:** 12/12 hits on both `chunks.jsonl` and
`chunks.core.jsonl` (previously 7/12).

Each chunk in `chunks.jsonl`:

- `text_for_embedding`: what we index (BM25 now, a dense multilingual model later)
- `context`: publisher, title and date header plus the text, pasted into the prompt as `[Qn]`
- `citation`, `url`: shown to the user
- `tier`: `core` (Franchise, Selbstbehalt, cap, calendar year, sample bills, ombudsman), `extended`, `background`
- `authority` / `authority_rank`, `lang` (de/fr/it), `topics`, `last_modified`

`chunks.core.jsonl` (default `RAG_FILE`, 1,194 chunks) is the minimum scope and keeps an 8B model
focused. `chunks.jsonl` (all 11,373 curated chunks) also covers premiums, models, abroad/EU,
cross-border workers, maternity and the insurance card. Since curation removed the noise, it is the
better default for open questions.

Known caveat: the CSS page "Kostenbeteiligung" contains a franchise recommendation ("Unter CHF 2'000?
Wählen Sie Franchise CHF 2'500"). The system prompt forbids recommendations, and the curated answer
for test case 7 gives neutral factors, but check model outputs for this.

## Sample bills (ground truth for the calculator)

| Bill | Franchise | Total | Franchise part | Selbstbehalt | Insurer |
| --- | --- | --- | --- | --- | --- |
| Anna | 500 | 1,200 | 500 | 70 | 630 |
| Lea | 2,500 | 1,200 | 1,200 | 0 | 0 |
| Test Q2/Q9 | 300 | 1,000 | 300 | 70 | 630 |

All three are covered by `tests/test_calculator.py`.

## Open work / ideas

- Fill in `data/*.txt` with exact Swiss German transcripts and measure ASR word error rate per dialect.
- Try a Swiss-German fine-tuned Whisper; compare with `large-v3`.
- Back the rule-based router with an Apertus classification prompt; the rules were written against the
  10 known questions, so test them on new phrasings.
- Add dense retrieval (multilingual e5/bge) alongside BM25 for paraphrases.
- Optional: TTS read-out with an open-weights model; myCSS widget mock-up.
