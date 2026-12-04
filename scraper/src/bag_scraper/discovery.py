"""URL discovery: sitemaps and URL normalisation."""

from __future__ import annotations

import gzip
import logging
from urllib.parse import urljoin, urlsplit, urlunsplit

from lxml import etree

from .config import Settings
from .http import PoliteClient

log = logging.getLogger(__name__)


def normalize_url(url: str, base: str | None = None) -> str | None:
    """Absolute URL without fragment, query or trailing slash; None for non-http links."""
    url = url.strip()
    if not url or url.startswith(("mailto:", "tel:", "javascript:", "#")):
        return None
    if base:
        url = urljoin(base, url)
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        return None
    path = parts.path or "/"
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")
    if path.endswith((".html", ".htm")) and path.rsplit("/", 1)[-1].startswith("index."):
        path = path.rsplit("/", 1)[0] or "/"
    return urlunsplit((parts.scheme, parts.netloc.lower(), path, "", ""))


def _parse_sitemap(content: bytes) -> tuple[list[str], list[str]]:
    """Return (child_sitemaps, page_urls) from a sitemap or sitemap index."""
    if content[:2] == b"\x1f\x8b":
        content = gzip.decompress(content)
    parser = etree.XMLParser(resolve_entities=False, no_network=True, recover=True)
    root = etree.fromstring(content, parser=parser)
    if root is None:
        return [], []
    tag = etree.QName(root).localname
    # iter(tag=Element) skips comments / processing instructions (WordPress sitemaps have them).
    locs = [
        el.text.strip() for el in root.iter(tag=etree.Element)
        if etree.QName(el).localname == "loc" and el.text
    ]
    if tag == "sitemapindex":
        return locs, []
    return [], locs


def sitemap_urls(client: PoliteClient, settings: Settings) -> list[str]:
    """All page URLs from the site's sitemaps, filtered by language and include/exclude rules."""
    roots = client.sitemaps_from_robots() or [f"{settings.base_url}/sitemap.xml"]
    queue, seen_maps, pages = list(roots), set(), []
    while queue:
        sm = queue.pop(0)
        if sm in seen_maps:
            continue
        seen_maps.add(sm)
        # Skip per-language sitemaps for languages we do not want (e.g. /sitemap/fr.xml).
        stem = urlsplit(sm).path.rsplit("/", 1)[-1].split(".")[0].lower()
        if stem in ("de", "fr", "it", "en") and settings.languages and stem not in settings.languages:
            continue
        r = client.get(sm)
        if r.status != 200:
            log.warning("Sitemap %s returned HTTP %s", sm, r.status)
            continue
        children, locs = _parse_sitemap(r.content)
        queue.extend(children)
        pages.extend(locs)
        log.info("Sitemap %s: %d child sitemaps, %d URLs", sm, len(children), len(locs))

    out, seen = [], set()
    for u in pages:
        n = normalize_url(u)
        if n and n not in seen and settings.url_allowed(n):
            seen.add(n)
            out.append(n)
    return out
