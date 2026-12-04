"""Crawl orchestration: discover -> fetch -> extract -> save."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .chunking import chunk_markdown
from .config import Settings, is_document_url
from .discovery import normalize_url, sitemap_urls
from .documents import pdf_to_text
from .extract import Page, extract_page
from .http import PoliteClient

log = logging.getLogger(__name__)


@dataclass
class CrawlStats:
    discovered: int = 0
    pages_saved: int = 0
    pages_skipped_robots: int = 0
    errors: list[dict] = field(default_factory=list)
    documents_saved: int = 0
    documents_skipped: int = 0
    chunks: int = 0
    started_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    finished_at: str = ""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _slug(url: str) -> str:
    path = unquote(urlsplit(url).path).strip("/") or "index"
    slug = re.sub(r"[^\w.\-/]+", "-", path).replace("/", "__")
    if len(slug) > 150:
        slug = slug[:130] + "-" + hashlib.sha1(url.encode()).hexdigest()[:10]
    return slug


def _write_markdown(md_dir: Path, page: Page, fetched_at: str) -> None:
    front = {
        "url": page.url,
        "title": page.title,
        "lang": page.lang,
        "last_modified": page.last_modified,
        "fetched_at": fetched_at,
        "breadcrumbs": page.breadcrumbs,
    }
    lines = ["---"] + [f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in front.items()] + ["---", ""]
    body = page.text if page.text.lstrip().startswith("# ") else f"# {page.title}\n\n{page.text}"
    (md_dir / f"{_slug(page.url)}.md").write_text("\n".join(lines) + body + "\n", encoding="utf-8")


def crawl(settings: Settings) -> CrawlStats:
    out = settings.out_dir
    md_dir = out / "markdown"
    doc_dir = out / "documents"
    for d in (out, md_dir):
        d.mkdir(parents=True, exist_ok=True)
    stats = CrawlStats()
    (out / "site.json").write_text(json.dumps({
        "site": settings.site, "source_name": settings.source_name,
        "source_kind": settings.source_kind, "base_url": settings.base_url,
        "languages": list(settings.languages), "default_lang": settings.default_lang,
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    with PoliteClient(settings) as client:
        frontier: deque[tuple[str, int]] = deque()
        queued: set[str] = set()

        def enqueue(url: str, depth: int, *, seed: bool = False) -> None:
            if url in queued or is_document_url(url):
                return
            # Explicit seeds skip the include filter but must stay on the same site.
            ok = settings.same_site(url) if seed else settings.url_allowed(url)
            if ok:
                queued.add(url)
                frontier.append((url, depth))

        if settings.use_sitemap:
            for u in sitemap_urls(client, settings):
                enqueue(u, 0)
            log.info("Sitemap gave %d URLs after filtering", len(queued))
        for s in settings.seeds:
            n = normalize_url(s, base=settings.base_url)
            if n:
                enqueue(n, 0, seed=True)
        if not frontier:
            for lang in settings.languages or ("de",):
                enqueue(f"{settings.base_url}/{lang}", 0, seed=True)

        documents: dict[str, dict] = {}
        visited: set[str] = set()
        t0 = time.monotonic()

        with open(out / "pages.jsonl", "w", encoding="utf-8") as pages_f:
            while frontier:
                if settings.max_pages and stats.pages_saved >= settings.max_pages:
                    log.info("Reached --max-pages=%d", settings.max_pages)
                    break
                url, depth = frontier.popleft()
                if url in visited:
                    continue
                visited.add(url)
                if not client.allowed(url):
                    stats.pages_skipped_robots += 1
                    continue
                try:
                    r = client.get(url)
                except Exception as e:  # network errors after retries
                    stats.errors.append({"url": url, "error": repr(e)})
                    log.warning("Failed %s: %r", url, e)
                    continue
                if r.status != 200:
                    stats.errors.append({"url": url, "status": r.status})
                    log.warning("HTTP %s for %s", r.status, url)
                    continue

                final = normalize_url(r.url) or url
                if final != url:
                    if final in visited or not settings.url_allowed(final):
                        continue
                    visited.add(final)
                if "html" not in r.content_type:
                    if settings.download_documents and is_document_url(final):
                        documents.setdefault(final, {"url": final, "label": "", "linked_from": []})
                    continue

                page = extract_page(
                    r.text, final, r.headers,
                    main_selectors=settings.main_selectors,
                    noise_selectors=settings.noise_selectors,
                    default_lang=settings.default_lang,
                )
                fetched_at = _now()
                record = page.to_dict() | {
                    "fetched_at": fetched_at, "depth": depth, "site": settings.site,
                    "source_name": settings.source_name, "source_kind": settings.source_kind,
                }
                pages_f.write(json.dumps(record, ensure_ascii=False) + "\n")
                _write_markdown(md_dir, page, fetched_at)
                stats.pages_saved += 1

                for doc in page.documents:
                    if settings.url_allowed(doc["url"]):
                        entry = documents.setdefault(
                            doc["url"], {"url": doc["url"], "label": doc["label"], "linked_from": []}
                        )
                        entry["label"] = entry["label"] or doc["label"]
                        if final not in entry["linked_from"]:
                            entry["linked_from"].append(final)
                if depth < settings.follow_depth:
                    for link in page.links:
                        enqueue(link, depth + 1)

                if stats.pages_saved % 25 == 0:
                    rate = stats.pages_saved / max(1e-6, time.monotonic() - t0)
                    log.info(
                        "%d pages saved, %d queued (%.1f pages/s)",
                        stats.pages_saved, len(frontier), rate,
                    )

        stats.discovered = len(queued)
        # Always write the list of linked documents; download only if asked.
        with open(out / "documents.jsonl", "w", encoding="utf-8") as docs_f:
            if settings.download_documents:
                doc_dir.mkdir(exist_ok=True)
            for entry in documents.values():
                if settings.download_documents:
                    _download_document(client, settings, entry, doc_dir, stats)
                docs_f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    stats.chunks = build_chunks(out)
    stats.finished_at = _now()
    (out / "crawl_stats.json").write_text(json.dumps(asdict(stats), indent=2, ensure_ascii=False))
    return stats


def _download_document(
    client: PoliteClient, settings: Settings, entry: dict, doc_dir: Path, stats: CrawlStats
) -> None:
    url = entry["url"]
    if not client.allowed(url):
        entry["skipped"] = "robots.txt"
        stats.documents_skipped += 1
        return
    try:
        r = client.get(url, max_bytes=int(settings.max_document_mb * 1024 * 1024))
    except Exception as e:
        entry["error"] = repr(e)
        stats.documents_skipped += 1
        return
    if r.status != 200:
        entry["skipped"] = f"HTTP {r.status}"
        stats.documents_skipped += 1
        return

    name = unquote(urlsplit(r.url).path.rsplit("/", 1)[-1]) or "document"
    name = re.sub(r"[^\w.\-]+", "_", name)[-100:]
    path = doc_dir / f"{hashlib.sha1(url.encode()).hexdigest()[:10]}-{name}"
    path.write_bytes(r.content)
    entry.update(
        file=str(path.relative_to(settings.out_dir)),
        content_type=r.content_type,
        bytes=len(r.content),
        fetched_at=_now(),
    )
    is_pdf = r.content_type == "application/pdf" or r.content[:5] == b"%PDF-"
    if is_pdf:
        try:
            text, meta = pdf_to_text(r.content)
            entry["text"] = text
            entry["pdf"] = meta
            entry["title"] = meta.get("title") or entry.get("label") or name
        except Exception as e:
            entry["error"] = f"PDF extraction failed: {e!r}"
    stats.documents_saved += 1


def build_chunks(out_dir: Path, *, max_chars: int = 1500, overlap_chars: int = 200) -> int:
    """(Re)build chunks.jsonl from pages.jsonl and documents.jsonl."""
    out_dir = Path(out_dir)
    site_p = out_dir / "site.json"
    site = json.loads(site_p.read_text(encoding="utf-8")) if site_p.exists() else {}
    source = {k: site.get(k, "") for k in ("site", "source_name", "source_kind")}
    n = 0
    with open(out_dir / "chunks.jsonl", "w", encoding="utf-8") as f:
        pages_path = out_dir / "pages.jsonl"
        if pages_path.exists():
            for line in pages_path.open(encoding="utf-8"):
                p = json.loads(line)
                for c in chunk_markdown(
                    p["text"], url=p["url"], title=p["title"], lang=p["lang"],
                    last_modified=p.get("last_modified"),
                    max_chars=max_chars, overlap_chars=overlap_chars,
                ):
                    f.write(json.dumps(c.to_dict() | source, ensure_ascii=False) + "\n")
                    n += 1
        docs_path = out_dir / "documents.jsonl"
        if docs_path.exists():
            for line in docs_path.open(encoding="utf-8"):
                d = json.loads(line)
                if not d.get("text"):
                    continue
                first_page = d["linked_from"][0] if d.get("linked_from") else ""
                lang = urlsplit(first_page).path.strip("/").split("/", 1)[0] if first_page else ""
                if lang not in ("de", "fr", "it", "en"):
                    lang = site.get("default_lang") or ""
                for c in chunk_markdown(
                    d["text"], url=d["url"], title=d.get("title") or d.get("label") or d["url"],
                    lang=lang, source_type="document",
                    last_modified=(d.get("pdf") or {}).get("modified") or None,
                    max_chars=max_chars, overlap_chars=overlap_chars,
                ):
                    f.write(json.dumps(c.to_dict() | source, ensure_ascii=False) + "\n")
                    n += 1
    return n
