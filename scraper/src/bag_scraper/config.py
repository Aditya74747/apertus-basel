"""Crawler settings."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

DEFAULT_BASE_URL = "https://www.bag.admin.ch"
LANGUAGES = ("de", "fr", "it", "en")

# File types we treat as downloadable documents rather than HTML pages.
DOCUMENT_EXTENSIONS = (".pdf", ".docx", ".doc", ".xlsx", ".xls", ".pptx", ".csv", ".zip")


@dataclass
class Settings:
    base_url: str = DEFAULT_BASE_URL
    out_dir: Path = Path("data")
    languages: tuple[str, ...] = ("de",)
    # Regexes matched against the URL path. Empty include = everything.
    include: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    use_sitemap: bool = True
    seeds: list[str] = field(default_factory=list)
    # How many link hops to follow from the seeds/sitemap URLs (0 = none).
    follow_depth: int = 0
    max_pages: int | None = None
    download_documents: bool = False
    max_document_mb: float = 25.0
    delay: float = 1.0
    timeout: float = 30.0
    retries: int = 3
    refresh: bool = False
    respect_robots: bool = True
    contact: str = ""
    # Language of pages whose path has no language prefix (e.g. kvg.org/privatpersonen = de).
    default_lang: str | None = None
    # Site-specific CSS selectors (tried first / removed in addition to the generic ones).
    main_selectors: list[str] = field(default_factory=list)
    noise_selectors: list[str] = field(default_factory=list)
    # Source metadata copied into every page and chunk, for citations in answers.
    site: str = "bag"
    source_name: str = "Bundesamt für Gesundheit (BAG)"
    source_kind: str = "authority"

    def __post_init__(self) -> None:
        self.base_url = self.base_url.rstrip("/")
        self.out_dir = Path(self.out_dir)
        self._include = [re.compile(p, re.IGNORECASE) for p in self.include]
        self._exclude = [re.compile(p, re.IGNORECASE) for p in self.exclude]

    @property
    def host(self) -> str:
        return urlsplit(self.base_url).netloc.lower()

    @property
    def user_agent(self) -> str:
        ua = "bag-scraper/0.1 (research crawler; polite, 1 request at a time)"
        if self.contact:
            ua += f" contact: {self.contact}"
        return ua

    def same_site(self, url: str) -> bool:
        """Same host, treating www.example.ch and example.ch as one site."""
        host = urlsplit(url).netloc.lower()
        return host.removeprefix("www.") == self.host.removeprefix("www.")

    def url_allowed(self, url: str) -> bool:
        """Same host, wanted language, and matching include/exclude filters."""
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not self.same_site(url):
            return False
        path = parts.path or "/"
        if self.languages:
            first = path.strip("/").split("/", 1)[0].lower()
            lang = first if first in LANGUAGES else self.default_lang
            # Documents (e.g. /dam/...) often have no language prefix; allow those.
            if lang is None:
                if not is_document_url(url):
                    return False
            elif lang not in self.languages:
                return False
        if self._exclude and any(rx.search(path) for rx in self._exclude):
            return False
        if self._include and not is_document_url(url):
            return any(rx.search(path) for rx in self._include)
        return True


    def path_lang(self, url: str) -> str | None:
        """Language from the first path segment, else the site's default language."""
        first = urlsplit(url).path.strip("/").split("/", 1)[0].lower()
        return first if first in LANGUAGES else self.default_lang


def is_document_url(url: str) -> bool:
    path = urlsplit(url).path.lower()
    return path.endswith(DOCUMENT_EXTENSIONS) or "/dam/" in path
