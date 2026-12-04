# Curated answers

Short, hand-written explanations for the questions the voicebot must handle (the challenge's
10 test cases and close variants). Each file is one source in the RAG corpus (site `curated`,
tier `core`). They exist because the official texts use legal terms ("Behandlungsdatum",
"Kalenderjahr") while callers say "Dezember" and "Januar"; a short plain-language passage
bridges that gap for a small model and for BM25 retrieval.

Rules for writing them:

- Only facts that are in the cited sources (law, BAG, ch.ch, CSS). No new rules, no advice.
- One topic per file, at most ~1,000 characters, so it stays one chunk.
- No recommendation for a franchise, model or insurer; amounts are examples, computed exactly.
- List every source under `source:` (label | URL). The bot shows these to the user.

Format:

```
---
title: Franchise und Selbstbehalt: der Unterschied
lang: de
source: Art. 64 KVG – Kostenbeteiligung | https://www.fedlex.admin.ch/eli/cc/1995/1328_1328_1328/de#art_64
source: ...
---
Text in Markdown.
```

`uv run bag-scraper build-rag` imports this folder automatically (option `--curated`).
Checked against the law in force on 2026-12-04 (KVG Stand 2026-07-01, KVV Stand 2026-08-01).
