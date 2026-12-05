"""A small, dependency-free retriever over data/rag/chunks.jsonl, plus the prompt for Apertus.

BM25 over lightly stemmed tokens works well for this corpus (exact legal terms such as
Franchise, Selbstbehalt, quote-part) and runs anywhere, also air-gapped. Swap in a dense
embedding model (e.g. a multilingual e5/bge model) later if you need paraphrase recall;
the chunk format already has `text_for_embedding` for that.
"""

from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

STOP = set("""
der die das den dem des ein eine einer eines einem und oder aber ich du sie er es wir ihr mir mich
mein meine meinen ist sind war bin hat habe haben wird werden kann können muss müssen soll nicht noch
schon auch nur wie was wer wo wann ob dass zu zum zur im in am an auf aus bei mit nach von vor für über
um so da dann wenn als bitte mal einfach ja nein grüezi gern gerne
le la les un une des du de et ou mais je tu il elle nous vous ils elles me mon ma mes est sont ai a
avoir être pour par sur dans avec que qui quoi ce cette ces ne pas plus déjà encore si
il lo gli i una uno di da e o ma io tu lui lei noi voi loro mi è sono ho ha per su con che non
the a an and or of to in on for is are be with what how do i my
""".split())

TIER_BOOST = {"core": 1.25, "extended": 1.0, "background": 0.8}
AUTHORITY_BOOST = {1: 1.1, 2: 1.0, 3: 1.0, 4: 1.05}


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def tokenize(text: str) -> list[str]:
    toks = re.findall(r"[a-z0-9]+", _fold(text))
    # Crude stemming: a 7-letter prefix merges most German/French inflections
    # (selbstbehalts -> selbstb, franchises -> franchi, kalenderjahr -> kalende).
    return [t[:7] for t in toks if t not in STOP and (len(t) > 1 or t.isdigit())]


@dataclass
class Hit:
    score: float
    chunk: dict


class BM25Index:
    def __init__(self, chunks: list[dict], k1: float = 1.4, b: float = 0.75) -> None:
        self.chunks = chunks
        self.k1, self.b = k1, b
        self.docs = [Counter(tokenize(c["text_for_embedding"])) for c in chunks]
        self.lens = [sum(d.values()) for d in self.docs]
        self.avg = sum(self.lens) / max(1, len(self.lens))
        df = Counter(t for d in self.docs for t in d)
        n = len(chunks)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.postings: dict[str, list[int]] = {}
        for i, d in enumerate(self.docs):
            for t in d:
                self.postings.setdefault(t, []).append(i)

    @classmethod
    def load(cls, rag_dir: Path | str = "data/rag", file: str = "chunks.jsonl") -> "BM25Index":
        path = Path(rag_dir) / file
        return cls([json.loads(l) for l in path.open(encoding="utf-8") if l.strip()])

    def search(self, query: str, k: int = 5, lang: str | None = None, per_source: int = 2) -> list[Hit]:
        q = Counter(tokenize(query))
        scores: dict[int, float] = {}
        for t in q:
            idf = self.idf.get(t)
            if idf is None:
                continue
            for i in self.postings[t]:
                tf = self.docs[i][t]
                norm = tf * (self.k1 + 1) / (tf + self.k1 * (1 - self.b + self.b * self.lens[i] / self.avg))
                scores[i] = scores.get(i, 0.0) + idf * norm
        ranked = []
        for i, s in scores.items():
            c = self.chunks[i]
            if lang and c["lang"] not in (lang, ""):
                continue
            s *= TIER_BOOST.get(c.get("tier", "extended"), 1.0) * AUTHORITY_BOOST.get(c.get("authority_rank", 9), 1.0)
            ranked.append((s, i))
        ranked.sort(reverse=True)
        hits, per = [], Counter()
        for s, i in ranked:
            c = self.chunks[i]
            if per[c["source_id"]] >= per_source:  # keep the context diverse
                continue
            per[c["source_id"]] += 1
            hits.append(Hit(s, c))
            if len(hits) == k:
                break
        return hits


SYSTEM_PROMPT = """Du bist ein Informations-Assistent zur Schweizer Grundversicherung (KVG).
Regeln:
1. Antworte NUR mit Informationen aus den QUELLEN unten. Steht etwas nicht darin, sag das offen.
2. Belege deine Aussagen mit der Quelle in eckigen Klammern am Satzende, z. B. [Q1].
3. Keine Empfehlung für eine bestimmte Franchise, ein Modell oder eine Versicherung. Nenne stattdessen
   neutrale Faktoren und einen nächsten Schritt (z. B. priminfo.admin.ch oder eine persönliche Beratung).
4. Keine medizinische und keine individuelle rechtliche Beratung.
5. Fehlen für eine Berechnung Angaben (Franchise, Rechnungsbetrag, im Jahr bereits bezahlte Kosten),
   stelle EINE gezielte Rückfrage oder rechne ein klar als Beispiel bezeichnetes Beispiel.
6. Nimm keine Versichertennummer und keine persönlichen Rechnungsdaten entgegen. Verweise auf
   myCSS oder das Kundencenter.
7. Antworte in der unten vorgegebenen Sprache (Schweizerdeutsch -> Hochdeutsch), kurz und in einfachen Worten.
Quellen mit "synthetic" sind erfundene Beispiele, keine Regeln."""


def build_prompt(question: str, hits: list[Hit]) -> list[dict]:
    """Chat messages for an OpenAI-compatible endpoint serving Apertus (LLM_BASE_URL)."""
    sources = "\n\n".join(
        f"[Q{n}] {h.chunk['context']}\nURL: {h.chunk['url']}" for n, h in enumerate(hits, 1)
    )
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"QUELLEN:\n\n{sources}\n\nFRAGE: {question}"},
    ]


def evaluate(index: BM25Index, tests_path: Path, k: int = 5) -> list[dict]:
    """Hit@k: does a top-k chunk come from one of the expected sources?"""
    rows = []
    for l in Path(tests_path).open(encoding="utf-8"):
        t = json.loads(l)
        hints = [h.lower() for h in t.get("expected_source_hints", [])]
        for field in ("question", "question_de"):
            q = t.get(field)
            if not q or (field == "question_de" and q == t["question"]):
                continue
            hits = index.search(q, k=k)
            found = [h for h in hits if any(x in (h.chunk["url"] + " " + h.chunk["title"]).lower() for x in hints)]
            rows.append({
                "id": t["id"], "variant": field, "intent": t["intent"], "hit": bool(found),
                "top": [f"{h.chunk['site']}: {h.chunk['title'][:60]}" for h in hits[:3]],
            })
    return rows
