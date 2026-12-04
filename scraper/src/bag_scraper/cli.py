"""Command-line interface: `uv run bag-scraper crawl|chunk ...`."""

from __future__ import annotations

import argparse
import json
from typing import Any
import logging
import sys
from pathlib import Path

from .config import LANGUAGES, Settings
from .crawler import build_chunks, crawl
from .rag import build_rag
from .sites import HEALTH_INSURANCE, SITES, SiteProfile

# Ready-made filters for an insurance chatbot (matched against the URL path).
PRESETS: dict[str, list[str]] = {"health-insurance": HEALTH_INSURANCE}


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="bag-scraper",
        description="Scrape www.bag.admin.ch into clean Markdown/JSONL for a chatbot.",
    )
    p.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("crawl", help="discover, download and extract pages of one site")
    c.add_argument("--site", choices=sorted(SITES), default="bag",
                   help="site profile to use (default: bag); see `bag-scraper sites`")
    c.add_argument("--out", type=Path, default=None, help="output folder (default: data/<site>)")
    c.add_argument("--base-url", default=None, help="override the profile's base URL")
    c.add_argument(
        "--lang", nargs="+", default=["de"], choices=LANGUAGES,
        help="languages to keep (default: de)",
    )
    c.add_argument("--all-pages", action="store_true",
                   help="ignore the profile's built-in topic filter (crawl the whole site)")
    c.add_argument("--include", nargs="*", default=[], metavar="REGEX",
                   help="only keep URLs whose path matches one of these regexes")
    c.add_argument("--exclude", nargs="*", default=[], metavar="REGEX",
                   help="drop URLs whose path matches one of these regexes")
    c.add_argument("--preset", choices=sorted(PRESETS),
                   help="add a ready-made --include filter (e.g. health-insurance)")
    c.add_argument("--seed", nargs="*", default=[], metavar="URL",
                   help="extra start URLs (absolute or site-relative)")
    c.add_argument("--no-sitemap", action="store_true", help="do not use sitemap.xml")
    c.add_argument("--follow", type=int, default=None, metavar="DEPTH",
                   help="follow in-site links this many hops from the start URLs (default: profile)")
    c.add_argument("--max-pages", type=int, default=None)
    c.add_argument("--documents", action="store_true",
                   help="download linked PDFs/documents and extract PDF text")
    c.add_argument("--max-document-mb", type=float, default=25.0)
    c.add_argument("--delay", type=float, default=1.0,
                   help="seconds between requests (default 1.0; please stay polite)")
    c.add_argument("--timeout", type=float, default=30.0)
    c.add_argument("--retries", type=int, default=3)
    c.add_argument("--refresh", action="store_true", help="ignore the on-disk cache and refetch")
    c.add_argument("--contact", default="", help="email/URL added to the User-Agent")
    c.add_argument("--ignore-robots", action="store_true", help=argparse.SUPPRESS)

    a = sub.add_parser("crawl-all", help="crawl every site profile into data/<site>")
    a.add_argument("--sites", nargs="+", choices=sorted(SITES), default=sorted(SITES))
    a.add_argument("--data", type=Path, default=Path("data"), help="parent folder (default: data)")
    a.add_argument("--lang", nargs="+", default=["de", "fr"], choices=LANGUAGES,
                   help="languages to keep (default: de fr)")
    a.add_argument("--documents", action="store_true", help="download linked PDFs too")
    a.add_argument("--max-pages", type=int, default=None, help="per site")
    a.add_argument("--delay", type=float, default=1.0)
    a.add_argument("--refresh", action="store_true")
    a.add_argument("--contact", default="")

    r = sub.add_parser("build-rag", help="merge all crawled sites into a RAG corpus (data/rag)")
    r.add_argument("--data", type=Path, default=Path("data"))
    r.add_argument("--out", type=Path, default=None, help="default: <data>/rag")
    r.add_argument("--max-chars", type=int, default=1200,
                   help="chunk size; ~300 tokens suits an 8B model with 4-6 retrieved chunks")
    r.add_argument("--overlap", type=int, default=150)
    r.add_argument("--curated", type=Path, default=Path("curated"),
                   help="folder with hand-written answers to add as tier core (default: curated)")
    r.add_argument("--no-curation", action="store_true",
                   help="keep every crawled source (skip the rules in curation.py)")

    u = sub.add_parser("publish", help="copy the built corpus into the committed knowledge/ folder")
    u.add_argument("--rag", type=Path, default=Path("data/rag"), help="built corpus (default: data/rag)")
    u.add_argument("--out", type=Path, default=Path("../knowledge"),
                   help="target folder, replaced (default: ../knowledge, the repo root)")

    sub.add_parser("sites", help="list the available site profiles")

    q = sub.add_parser("ask", help="retrieve the top chunks for a question (and print the prompt)")
    q.add_argument("question")
    q.add_argument("--rag", type=Path, default=Path("data/rag"))
    q.add_argument("-k", type=int, default=5)
    q.add_argument("--lang", default=None, help="only chunks in this language")
    q.add_argument("--prompt", action="store_true", help="print the full chat prompt for Apertus")

    e = sub.add_parser("eval", help="retrieval hit@k on the challenge's 10 test questions")
    e.add_argument("--rag", type=Path, default=Path("data/rag"))
    e.add_argument("-k", type=int, default=5)

    v = sub.add_parser("provider", help="import the challenge's synthetic bills and test questions")
    v.add_argument("--dir", type=Path, required=True,
                   help="the provider's data folder (with the PDFs and data_description.md)")
    v.add_argument("--out", type=Path, default=Path("data/provider"))

    w = sub.add_parser("law", help="fetch KVG/KVV/KLV from Fedlex, one source per article")
    w.add_argument("--out", type=Path, default=Path("data/fedlex"))
    w.add_argument("--lang", nargs="+", default=["de", "fr", "it"], choices=LANGUAGES)
    w.add_argument("--acts", nargs="+", default=["KVG", "KVV", "KLV"], choices=["KVG", "KVV", "KLV"])
    w.add_argument("--refresh", action="store_true")

    k = sub.add_parser("chunk", help="rebuild chunks.jsonl from an existing crawl")
    k.add_argument("--out", type=Path, default=Path("data/bag"))
    k.add_argument("--max-chars", type=int, default=1500)
    k.add_argument("--overlap", type=int, default=200)
    return p


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)

    if args.command == "chunk":
        n = build_chunks(args.out, max_chars=args.max_chars, overlap_chars=args.overlap)
        print(f"Wrote {n} chunks to {args.out / 'chunks.jsonl'}")
        return 0

    if args.command == "sites":
        for p in SITES.values():
            print(f"{p.key:10} {p.base_url:32} {p.kind:10} {p.description}")
        return 0

    if args.command in ("ask", "eval"):
        from .retrieve import BM25Index, build_prompt, evaluate

        index = BM25Index.load(args.rag)
        if args.command == "ask":
            hits = index.search(args.question, k=args.k, lang=args.lang)
            if args.prompt:
                print(json.dumps(build_prompt(args.question, hits), ensure_ascii=False, indent=2))
                return 0
            for n, h in enumerate(hits, 1):
                c = h.chunk
                print(f"[Q{n}] {h.score:.1f} {c['tier']:10} {c['publisher']} | {c['title']} > {c['section']}")
                print(f"     {c['url']}")
                print("     " + c["text"][:300].replace("\n", " ") + "\n")
            return 0
        rows = evaluate(index, args.rag / "eval" / "test_questions.jsonl", k=args.k)
        for r in rows:
            print(f"{'OK  ' if r['hit'] else 'MISS'} #{r['id']:<2} {r['variant']:11} {r['intent']:24} {r['top'][0] if r['top'] else ''}")
        print(f"hit@{args.k}: {sum(r['hit'] for r in rows)}/{len(rows)}")
        return 0

    if args.command == "provider":
        from .provider import import_provider, import_test_set

        n = import_provider(args.dir, args.out)
        desc = next(iter(sorted(args.dir.rglob("data_description.md"))), None)
        q = import_test_set(desc, args.out / "test_questions.jsonl") if desc else 0
        print(f"[provider] {n} synthetic bills, {q} test questions -> {args.out.resolve()}")
        return 0

    if args.command == "law":
        from .fedlex import fetch_law

        n = fetch_law(args.out, tuple(args.lang), tuple(args.acts), refresh=args.refresh)
        print(f"[fedlex] Saved {n} articles -> {args.out.resolve()}")
        return 0

    if args.command == "build-rag":
        out = args.out or args.data / "rag"
        m = build_rag(args.data, out, max_chars=args.max_chars, overlap_chars=args.overlap,
                      curate=not args.no_curation, curated_dir=args.curated)
        print(f"Wrote {m['chunks']} chunks from {m['sources']} sources -> {out.resolve()}")
        print(f"Curation report: {(out / 'curation.md').resolve()}")
        return 0

    if args.command == "publish":
        from .rag import publish

        copied = publish(args.rag, args.out)
        print(f"Published {', '.join(copied)} -> {args.out.resolve()}")
        return 0

    if args.command == "crawl-all":
        for key in args.sites:
            profile = SITES[key]
            langs = tuple(l for l in args.lang if l in profile.languages)
            settings = settings_for(
                profile, out_dir=args.data / key, languages=langs,
                download_documents=args.documents, max_pages=args.max_pages,
                delay=args.delay, refresh=args.refresh, contact=args.contact,
            )
            logging.info("=== %s (%s) ===", profile.name, profile.base_url)
            _report(crawl(settings), settings)
        return 0

    profile = SITES[args.site]
    include = list(args.include) + (PRESETS[args.preset] if args.preset else [])
    if not args.all_pages and not include:
        include = list(profile.include)
    overrides = dict(
        out_dir=args.out or Path("data") / profile.key,
        languages=tuple(args.lang),
        include=include,
        exclude=list(profile.exclude) + list(args.exclude),
        max_pages=args.max_pages,
        download_documents=args.documents,
        max_document_mb=args.max_document_mb,
        delay=args.delay,
        timeout=args.timeout,
        retries=args.retries,
        refresh=args.refresh,
        respect_robots=not args.ignore_robots,
        contact=args.contact,
    )
    if args.base_url:
        overrides["base_url"] = args.base_url
    if args.no_sitemap:
        overrides["use_sitemap"] = False
    if args.seed:
        overrides["seeds"] = list(profile.seeds) + list(args.seed)
    if args.follow is not None:
        overrides["follow_depth"] = args.follow
    settings = settings_for(profile, **overrides)
    _report(crawl(settings), settings)
    return 0


def settings_for(profile: SiteProfile, **overrides) -> Settings:
    """Settings from a site profile; keyword arguments override profile values."""
    values: dict[str, Any] = dict(
        base_url=profile.base_url,
        include=list(profile.include),
        exclude=list(profile.exclude),
        use_sitemap=profile.use_sitemap,
        seeds=list(profile.seeds),
        follow_depth=profile.follow_depth,
        default_lang=profile.default_lang,
        main_selectors=list(profile.main_selectors),
        noise_selectors=list(profile.noise_selectors),
        site=profile.key,
        source_name=profile.name,
        source_kind=profile.kind,
    )
    values.update(overrides)
    return Settings(**values)


def _report(stats, settings: Settings) -> None:
    print(
        f"[{settings.site}] Saved {stats.pages_saved} pages, {stats.documents_saved} documents, "
        f"{stats.chunks} chunks -> {settings.out_dir.resolve()}"
        + (f" ({len(stats.errors)} errors, see crawl_stats.json)" if stats.errors else "")
    )


if __name__ == "__main__":
    sys.exit(main())
