# Architecture and data

## Repository layout

```
README.md, technical_report.md,        template files (do not rename or move)
challenge_description.md, LICENSE
data/                                  challenge data from the template: 10 voice questions (.wav/.mp3),
                                       data_description.md (expected behaviour), 2 synthetic bills (PDF)
eval/test_questions.jsonl              the 10 test cases, parsed, with intent + expected source hints
src/css_voicebot/                      the voicebot (uv package, CLI: css-voicebot)
  config.py      LLM_NAME / LLM_BASE_URL / LLM_API_KEY, RAG paths, ASR model (from .env)
  intents.py     rule-based router: explain | calculate | clarify | guardrail_recommendation | refer_personal_data
  calculator.py  Franchise -> 10 % Selbstbehalt -> annual cap (700 adults / 350 children), exact in code
  pipeline.py    question -> intent -> BM25 retrieval (+ calculation) -> Apertus -> answer + sources
  llm.py         OpenAI-compatible client for Apertus
  asr.py         local Whisper (faster-whisper), optional extra "voice"
  app.py         Gradio demo with microphone, optional extra "ui"
  cli.py         ask | voice | calc | eval | ui
scraper/                               bag-scraper (uv workspace member): builds the RAG corpus
tests/                                 calculator + intent tests (scraper has its own tests)
docs/                                  diagrams and notes for the technical report
```

## Request flow

```
audio ──► ASR (Whisper, local) ──► text ──► intent router
                                              │
            refer_personal_data ◄─────────────┤  fixed hand-over text, no retrieval, no LLM, nothing stored
                                              │
            calculate ──► calculator.py ──────┤  numbers computed in code
                                              ▼
                              BM25 over scraper/data/rag/chunks*.jsonl
                                              ▼
                 system prompt (rules + per-intent task) + [Q1..Qk] sources + calculation
                                              ▼
                                   Apertus v1.5 (LLM_BASE_URL)
                                              ▼
                               answer text + citations shown to the user
```

## The knowledge base (what the scraper produces)

`scraper/` crawls public sources politely (1 req/s, robots.txt, HTTP cache) and merges them into
`scraper/data/rag/`. Scraped output is **not** committed (several GB incl. cache); rebuild it with the
README commands, or copy `data/rag/` from a teammate and set `RAG_DIR`.

| Site key | Source | Kind | Used for |
| --- | --- | --- | --- |
| `fedlex` | KVG, KVV, KLV law texts, one chunk per article | authority | the rules (Art. 64 KVG, Art. 103 KVV ...) |
| `bag` | bag.admin.ch pages + linked PDFs | authority | official explanations |
| `chch`, `priminfo`, `kvg` | ch.ch, priminfo.admin.ch, kvg.org | authority | plain-language explanations, premium calculator |
| `ombudsman` | om-kv.ch | ombudsman | where to refer disputes |
| `css` | css.ch | insurer | CSS processes, contact channels, myCSS |
| `provider` | the two synthetic bills (Anna, Lea) | synthetic | examples only, never a rule |

Snapshot on 2026-12-04 (crawl still running): `bag` 556 pages (de 199 / fr 210 / it 147) and 4,114
PDFs, `fedlex` 1,381 articles, `provider` 2 bills + 10 test questions. A trial `build-rag` gave
~168k chunks from 4,881 sources, most of them from BAG PDFs (tier `background`).

Each chunk in `chunks.jsonl`:

- `text_for_embedding`: what we index (BM25 now, a dense multilingual model later)
- `context`: publisher, title and date header plus the text, pasted into the prompt as `[Qn]`
- `citation`, `url`: shown to the user
- `tier`: `core` (Franchise, Selbstbehalt, cap, calendar year, sample bills, ombudsman), `extended`, `background`
- `authority` / `authority_rank`, `lang` (de/fr/it), `topics`, `last_modified`

`chunks.core.jsonl` (default `RAG_FILE`) is the minimum scope and keeps an 8B model focused. Switch to
`chunks.jsonl` for broader questions.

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
