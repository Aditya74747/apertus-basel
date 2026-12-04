"""Merge the per-site crawls into one RAG corpus for a small model (e.g. Apertus 8B).

Input:  data/<site>/pages.jsonl, documents.jsonl, site.json   (one folder per site)
Output: data/rag/
    chunks.jsonl          every chunk with text, citation and metadata (the retrieval index)
    chunks.<lang>.jsonl   the same, split by language
    sources.jsonl         one line per source page/document (for citation lookup)
    corpus/<site>/*.md    one clean Markdown file per source, with front matter
    manifest.json         counts per site / language / topic, build time, settings

Design choices for an 8B model:
- Small, self-contained chunks (default 1200 chars, about 300 tokens), so 4-6 chunks
  fit easily into the prompt next to the system instructions and the question.
- Every chunk carries a ready-made `context` header (publisher, title, section, date)
  so the model always sees where a passage comes from and how current it is.
- Exact duplicates (the same text published under several URLs) are merged.
- `topics` tags and `authority` allow filtering or boosting before/after retrieval,
  e.g. prefer federal sources for legal rules, CSS pages for CSS-specific processes.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from .chunking import chunk_markdown

# Lower number = more authoritative. Used for ranking ties and for the prompt.
AUTHORITY = {"authority": 1, "ombudsman": 2, "insurer": 3, "synthetic": 4}

# Keyword topic tags (DE/FR/IT/EN stems), matched on title + section + text.
TOPICS: dict[str, list[str]] = {
    "deductible": ["franchise", "franchigia", "deductible", "wahlfranchise"],
    "cost_sharing": ["selbstbehalt", "quote-part", "quota parte", "aliquota", "kostenbeteiligung",
                     "participation aux co", "partecipazione ai costi", "co-payment", "spitalbeitrag",
                     "contribution aux frais de s"],
    "premiums": ["prämie", "praemie", "prime", "premi", "premium", "prämienrechner"],
    "premium_reduction": ["prämienverbilligung", "praemienverbilligung", "réduction des primes",
                          "reduction des primes", "riduzione dei premi", "premium reduction", "ipv"],
    "insurance_models": ["hausarzt", "médecin de famille", "medecin de famille", "medico di famiglia",
                         "hmo", "telmed", "multimed", "versicherungsmodell", "modèle d'assurance",
                         "modello assicurativo", "family doctor", "callmed", "netzwerk"],
    "basic_insurance": ["grundversicherung", "obligatorische krankenpflegeversicherung", "okp", "kvg",
                        "lamal", "assurance de base", "assicurazione di base", "basic insurance",
                        "assurance obligatoire des soins"],
    "supplementary_insurance": ["zusatzversicherung", "assurance complémentaire",
                                "assicurazione complementare", "supplementary insurance", "vvg"],
    "hospital": ["spital", "hôpital", "hopital", "ospedale", "hospital", "spitalliste",
                 "liste hospitalière", "stationär", "stationnaire"],
    "bills_reimbursement": ["rechnung", "facture", "fattura", "invoice", "rückerstattung",
                            "remboursement", "rimborso", "tiers garant", "tiers payant",
                            "leistungsabrechnung", "rückforderungsbeleg"],
    "benefits": ["leistung", "prestation", "prestazion", "benefit", "kostenübernahme",
                 "prise en charge", "assunzione dei costi"],
    "medicines": ["medikament", "arzneimittel", "médicament", "medicament", "medicamento",
                  "farmac", "spezialitätenliste", "liste des spécialités", "generik", "générique"],
    "switching_cancellation": ["wechsel", "kündig", "kuendig", "résili", "changer de caisse",
                               "disdett", "cambiare cassa", "switch", "cancel"],
    "abroad_eu_efta": ["ausland", "étranger", "estero", "abroad", "eu/efta", "eu-efta", "efta",
                       "grenzgänger", "frontalier", "frontalieri", "ehic", "europäische krankenversicherungskarte"],
    "maternity": ["mutterschaft", "maternité", "maternita", "maternità", "schwangerschaft",
                  "grossesse", "gravidanza", "maternity"],
    "accident": ["unfall", "accident", "infortunio"],
    "tariffs": ["tarif", "tardoc", "tarmed", "pauschale", "forfait", "swissdrg"],
    "disputes_ombudsman": ["ombudsman", "ombudsstelle", "médiat", "mediat", "beschwerde",
                           "réclamation", "reclamo", "einsprache", "opposition", "verfügung"],
    "obligation_to_insure": ["versicherungspflicht", "obligation de s'assurer", "obbligo d'assicurazione",
                             "obligation to insure", "befreiung", "exemption"],
}


# Priority tiers. "core" = the challenge's minimum scope (deductible, co-payment, annual cap,
# calendar year, children vs adults, sample bill, where to get help); feed these first.
CORE_TOPICS = {"deductible", "cost_sharing", "disputes_ombudsman"}
EXTENDED_TOPICS = {
    "premiums", "premium_reduction", "insurance_models", "basic_insurance", "hospital",
    "bills_reimbursement", "switching_cancellation", "abroad_eu_efta", "maternity",
    "obligation_to_insure", "accident", "supplementary_insurance", "benefits",
}
# Law articles that are core whatever their wording (KVG 64, KVV 93-105: cost sharing).
CORE_LAW_RX = re.compile(r"(1328_1328_1328/\w+#art_64[a-z]?$)|(3867_3867_3867/\w+#art_(9[3-9]|10[0-5])[a-z]?$)")


# Bills, dispatches, consultations, reform projects: they describe PROPOSED or past rules.
# A voicebot must not quote them as the current rule, so they never rank as core.
LEGISLATIVE_RX = re.compile(
    r"botschaft|vernehmlassung|ergebnisbericht|erl(ä|ae)uternde[rn]? bericht|vorentwurf|entwurf|"
    r"parlamentarische initiative|motion|postulat|^änderung|^aenderung|anderung-d|aenderung-d|"
    r"message du conseil|consultation|rapport explicatif|avant-projet|projet de|modification d|"
    r"messaggio|consultazione|rapporto esplicativo|avamprogetto|modifica d|revision|révision",
    re.IGNORECASE,
)


def is_legislative(title: str, url: str) -> bool:
    return bool(LEGISLATIVE_RX.search(title) or LEGISLATIVE_RX.search(urlsplit(url).path))


def _tier(site: str, url: str, topics: list[str], text: str, *, kind: str = "page", title: str = "") -> str:
    if site == "provider" or CORE_LAW_RX.search(url):
        return "core"
    if site != "fedlex" and is_legislative(title, url):
        return "background"
    if site == "fedlex":
        # Other articles: only cost-sharing ones are core, the rest is reference material.
        return "extended" if set(topics) & (CORE_TOPICS | EXTENDED_TOPICS) else "background"
    if set(topics) & CORE_TOPICS:
        # PDFs are long reports; their passages are context, not the primary answer.
        return "extended" if kind == "document" else "core"
    if set(topics) & EXTENDED_TOPICS:
        return "extended"
    return "background"


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def _topics(*texts: str) -> list[str]:
    hay = _norm(" ".join(t for t in texts if t))
    return [t for t, words in TOPICS.items() if any(w in hay for w in words)]


def _iso_date(value: str | None) -> str | None:
    """Best-effort YYYY-MM-DD from '15.10.2026', '2025-07-30T13:00Z', 'D:20250101...'."""
    if not value:
        return None
    v = value.strip()
    m = re.match(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", v)
    if m:
        return f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}"
    m = re.match(r"(?:D:)?(\d{4})-?(\d{2})-?(\d{2})", v)
    if m:
        return f"{m[1]}-{m[2]}-{m[3]}"
    try:  # HTTP date
        from email.utils import parsedate_to_datetime

        return parsedate_to_datetime(v).date().isoformat()
    except (TypeError, ValueError):
        return None


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.open(encoding="utf-8") if l.strip()]


def _slug(url: str) -> str:
    path = urlsplit(url).path.strip("/") or "index"
    slug = re.sub(r"[^\w.\-]+", "-", path.replace("/", "__"))
    if len(slug) > 120:
        slug = slug[:100] + "-" + hashlib.sha1(url.encode()).hexdigest()[:10]
    return slug


def _doc_title(d: dict) -> str:
    """Link text is usually better than PDF metadata ("Dokumentvorlage", "Microsoft Word - x.docx")."""
    meta = (d.get("pdf") or {}).get("title") or ""
    label = re.sub(r"\s*\((PDF|pdf)[^)]*\)\s*$", "", d.get("label") or "").strip()
    bad_meta = not meta or re.search(r"vorlage|template|microsoft|untitled|^version|\.docx?$|^\s*$", meta, re.I)
    if label and len(label) > 8 and label.lower() not in ("pdf", "download", "herunterladen"):
        return label
    return meta if not bad_meta else (label or d["url"].rsplit("/", 1)[-1])


def _sources(site_dir: Path) -> tuple[dict, list[dict]]:
    """Site metadata and the list of source records (pages + documents with text)."""
    meta_p = site_dir / "site.json"
    meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else {}
    meta.setdefault("site", site_dir.name)
    meta.setdefault("source_name", site_dir.name)
    meta.setdefault("source_kind", "authority")
    sources = []
    for p in _read_jsonl(site_dir / "pages.jsonl"):
        if len(p.get("text") or "") < 80:
            continue  # empty shells, redirects, pure link lists
        sources.append({
            "url": p["url"], "type": "page", "lang": p.get("lang") or meta.get("default_lang") or "",
            "title": p.get("title") or p["url"], "description": p.get("description") or "",
            "breadcrumbs": p.get("breadcrumbs") or [], "last_modified": _iso_date(p.get("last_modified")),
            "fetched_at": p.get("fetched_at"), "text": p["text"],
        })
    for d in _read_jsonl(site_dir / "documents.jsonl"):
        if len(d.get("text") or "") < 80:
            continue
        first = (d.get("linked_from") or [""])[0]
        lang = urlsplit(first).path.strip("/").split("/", 1)[0] if first else ""
        if lang not in ("de", "fr", "it", "en"):
            lang = meta.get("default_lang") or ""
        sources.append({
            "url": d["url"], "type": "document", "lang": lang,
            "title": _doc_title(d),
            "description": d.get("label") or "", "breadcrumbs": [],
            "last_modified": _iso_date((d.get("pdf") or {}).get("modified")),
            "fetched_at": d.get("fetched_at"), "text": d["text"], "linked_from": d.get("linked_from", []),
        })
    return meta, sources


def build_rag(data_dir: Path, out_dir: Path, *, max_chars: int = 1200, overlap_chars: int = 150) -> dict:
    data_dir, out_dir = Path(data_dir), Path(out_dir)
    site_dirs = sorted(
        d for d in data_dir.iterdir()
        if d.is_dir() and d.resolve() != out_dir.resolve() and (d / "pages.jsonl").exists()
    )
    if out_dir.exists():
        shutil.rmtree(out_dir)
    (out_dir / "corpus").mkdir(parents=True)

    seen_text: dict[str, dict] = {}  # text hash -> chunk (for de-duplication)
    seen_source_text: dict[str, str] = {}  # whole-page hash -> url (mirror pages)
    chunks: list[dict] = []
    source_rows: list[dict] = []
    per_site, per_lang, per_topic, per_tier = Counter(), Counter(), Counter(), Counter()

    for site_dir in site_dirs:
        meta, sources = _sources(site_dir)
        site, publisher, kind = meta["site"], meta["source_name"], meta["source_kind"]
        corpus_dir = out_dir / "corpus" / site
        corpus_dir.mkdir(parents=True, exist_ok=True)

        for src in sources:
            page_hash = hashlib.sha1(_norm(src["text"]).encode()).hexdigest()
            if page_hash in seen_source_text:
                # Identical page under another URL (ch.ch publishes some pages twice).
                continue
            seen_source_text[page_hash] = src["url"]
            source_id = hashlib.sha1(src["url"].encode()).hexdigest()[:12]
            date = src["last_modified"]
            citation = f"{publisher}: {src['title']}" + (f" (Stand {date})" if date else "") + f" – {src['url']}"
            source_rows.append({
                "source_id": source_id, "site": site, "publisher": publisher, "authority": kind,
                "type": src["type"], "lang": src["lang"], "title": src["title"], "url": src["url"],
                "last_modified": date, "fetched_at": src["fetched_at"], "citation": citation,
                "breadcrumbs": src["breadcrumbs"],
            })

            front = {
                "source_id": source_id, "title": src["title"], "url": src["url"], "publisher": publisher,
                "authority": kind, "lang": src["lang"], "last_modified": date, "fetched_at": src["fetched_at"],
            }
            body = src["text"] if src["text"].lstrip().startswith("# ") else f"# {src['title']}\n\n{src['text']}"
            (corpus_dir / f"{_slug(src['url'])}.md").write_text(
                "---\n" + "".join(f"{k}: {json.dumps(v, ensure_ascii=False)}\n" for k, v in front.items())
                + "---\n\n" + body + "\n",
                encoding="utf-8",
            )

            for c in chunk_markdown(
                src["text"], url=src["url"], title=src["title"], lang=src["lang"],
                source_type=src["type"], last_modified=date,
                max_chars=max_chars, overlap_chars=overlap_chars, min_chars=60,
            ):
                key = hashlib.sha1(_norm(c.text).encode()).hexdigest()
                if key in seen_text:
                    dup = seen_text[key]
                    if src["url"] not in dup["also_at"] and src["url"] != dup["url"]:
                        dup["also_at"].append(src["url"])
                    continue
                header = " > ".join(x for x in (src["title"], c.section) if x)
                context = (
                    f"Quelle: {publisher} ({kind})"
                    + (f" | Stand: {date}" if date else "")
                    + (f" | Seite {c.page}" if c.page else "")
                    + f"\nTitel: {header}"
                )
                topics = _topics(src["title"], c.section, c.text)
                row = {
                    "id": f"{site}-{source_id}-{c.chunk_index:03d}",
                    "source_id": source_id,
                    "site": site,
                    "publisher": publisher,
                    "authority": kind,
                    "authority_rank": AUTHORITY.get(kind, 9),
                    "lang": src["lang"],
                    "type": src["type"],
                    "title": src["title"],
                    "section": c.section,
                    "url": src["url"],
                    "also_at": [],
                    "page": c.page,
                    "last_modified": date,
                    "topics": topics,
                    "tier": _tier(site, src["url"], topics, c.text, kind=src["type"], title=src["title"]),
                    "legislative_material": site != "fedlex" and is_legislative(src["title"], src["url"]),
                    "chunk_index": c.chunk_index,
                    "text": c.text,
                    # What to embed: header + text (gives the vector the topic context).
                    "text_for_embedding": f"{header}\n\n{c.text}",
                    # What to paste into the prompt: provenance header + text.
                    "context": f"{context}\n\n{c.text}",
                    "citation": citation,
                    "n_chars": len(c.text),
                }
                seen_text[key] = row
                chunks.append(row)
                per_site[site] += 1
                per_lang[src["lang"] or "unknown"] += 1
                per_topic.update(topics or ["other"])
                per_tier[row["tier"]] += 1

    def dump(path: Path, rows: list[dict]) -> None:
        with path.open("w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # Order: core first, then by authority, so a plain top-k cut keeps the best material.
    order = {"core": 0, "extended": 1, "background": 2}
    chunks.sort(key=lambda c: (order[c["tier"]], c["authority_rank"], c["site"], c["source_id"], c["chunk_index"]))
    dump(out_dir / "chunks.jsonl", chunks)
    dump(out_dir / "chunks.core.jsonl", [c for c in chunks if c["tier"] == "core"])
    for lang in sorted(per_lang):
        dump(out_dir / f"chunks.{lang}.jsonl", [c for c in chunks if (c["lang"] or "unknown") == lang])
    dump(out_dir / "sources.jsonl", source_rows)

    manifest = {
        "built_at": datetime.now(timezone.utc).isoformat(),
        "sites": [d.name for d in site_dirs],
        "sources": len(source_rows),
        "chunks": len(chunks),
        "chunk_max_chars": max_chars,
        "chunk_overlap_chars": overlap_chars,
        "chunks_per_site": dict(per_site),
        "chunks_per_lang": dict(per_lang),
        "chunks_per_topic": dict(per_topic.most_common()),
        "chunks_per_tier": dict(per_tier),
        "fields": {
            "text_for_embedding": "embed this (title > section + text)",
            "context": "paste this into the prompt (source, date, title + text)",
            "citation": "show this to the user as the reference",
            "authority": "authority (federal/public) | ombudsman | insurer (CSS)",
            "topics": "keyword tags for filtering/boosting",
        },
    }
    tests = data_dir / "provider" / "test_questions.jsonl"
    if tests.exists():
        (out_dir / "eval").mkdir(exist_ok=True)
        shutil.copy(tests, out_dir / "eval" / "test_questions.jsonl")
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    write_rag_docs(out_dir, manifest)
    return manifest


RAG_README = """# Knowledge base for the CSS voicebot (Apertus 8B RAG)

Built by `bag-scraper build-rag` on {built_at}. {chunks} chunks from {sources} sources.

## Files

| File | Use |
| --- | --- |
| `chunks.jsonl` | All chunks, ordered core -> extended -> background, then by authority |
| `chunks.core.jsonl` | Minimum scope only (franchise, Selbstbehalt, cap, calendar year, children, sample bills, ombudsman) |
| `chunks.<lang>.jsonl` | Per language (de, fr, it) |
| `sources.jsonl` | One row per source page/article/PDF with a ready `citation` |
| `corpus/<site>/*.md` | Every source as Markdown with front matter (url, publisher, date) |
| `eval/test_questions.jsonl` | The 10 challenge test cases: question, intent, expected behaviour, expected sources |
| `system_prompt.md` | Answer rules for Apertus |
| `manifest.json` | Counts per site / language / topic / tier |

## Chunk fields

- `text_for_embedding`: embed this (title > section, then text)
- `context`: paste this into the prompt (publisher, date, title, text)
- `citation`: show this to the user
- `url`, `title`, `section`, `page` (PDF page), `last_modified` (YYYY-MM-DD, source date)
- `site`, `publisher`, `authority` (`authority` | `ombudsman` | `insurer` | `synthetic`), `authority_rank` (1 = most authoritative)
- `tier` (`core` | `extended` | `background`), `topics` (keyword tags), `lang`, `also_at` (duplicate URLs)

## Recommended pipeline

1. Route the question (Apertus, JSON): intent = explain | calculate | clarify | recommendation | personal_data | out_of_scope.
2. Retrieve top 4-6 chunks: filter `lang` to the question language (plus `de` fallback), prefer `tier=core`,
   boost `authority_rank` 1. `bag-scraper ask "..."` does this with BM25; a multilingual embedding model on
   `text_for_embedding` improves paraphrase recall.
3. Compute any amounts in code (franchise -> 10% Selbstbehalt -> cap 700 adults / 350 children,
   Art. 64 KVG, Art. 103 KVV), never in the model.
4. Generate with `system_prompt.md` + the `context` of each hit labelled [Q1]..[Qn].
5. Validate: every [Qn] exists, every number equals the calculator's.

## Sources

{source_table}
"""


def write_rag_docs(out_dir: Path, manifest: dict) -> None:
    from .retrieve import SYSTEM_PROMPT

    (out_dir / "system_prompt.md").write_text(SYSTEM_PROMPT + "\n", encoding="utf-8")
    sites = {}
    for l in (out_dir / "sources.jsonl").open(encoding="utf-8"):
        r = json.loads(l)
        s = sites.setdefault(r["site"], {"publisher": r["publisher"], "authority": r["authority"], "n": 0})
        s["n"] += 1
    table = "| Site | Publisher | Kind | Sources | Chunks |\n| --- | --- | --- | --- | --- |\n" + "\n".join(
        f"| {k} | {v['publisher']} | {v['authority']} | {v['n']} | {manifest['chunks_per_site'].get(k, 0)} |"
        for k, v in sorted(sites.items())
    )
    (out_dir / "README.md").write_text(
        RAG_README.format(source_table=table, **{k: manifest[k] for k in ("built_at", "chunks", "sources")}),
        encoding="utf-8",
    )
