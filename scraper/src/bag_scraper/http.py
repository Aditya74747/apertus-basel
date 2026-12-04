"""A polite HTTP client: robots.txt, rate limiting, retries and an on-disk cache."""

from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.robotparser import RobotFileParser

import httpx

from .config import Settings

log = logging.getLogger(__name__)

RETRY_STATUS = {429, 500, 502, 503, 504}


@dataclass
class Response:
    url: str  # final URL after redirects
    status: int
    content: bytes
    headers: dict[str, str]
    from_cache: bool = False

    @property
    def content_type(self) -> str:
        return self.headers.get("content-type", "").split(";")[0].strip().lower()

    @property
    def text(self) -> str:
        return self.content.decode("utf-8", errors="replace")


class PoliteClient:
    def __init__(self, settings: Settings) -> None:
        self.s = settings
        self.cache_dir = settings.out_dir / "cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.client = httpx.Client(
            headers={
                "User-Agent": settings.user_agent,
                "Accept-Language": ",".join(settings.languages) or "de",
            },
            timeout=settings.timeout,
            follow_redirects=True,
        )
        self._last_request = 0.0
        self._delay = settings.delay
        self._robots: RobotFileParser | None = None
        if settings.respect_robots:
            self._load_robots()

    # -- robots.txt -----------------------------------------------------
    def _load_robots(self) -> None:
        url = f"{self.s.base_url}/robots.txt"
        rp = RobotFileParser(url)
        try:
            r = self._request(url)
            if r.status == 200:
                rp.parse(r.text.splitlines())
            else:
                rp.parse([])  # no robots.txt -> everything allowed
        except httpx.HTTPError as e:
            log.warning("Could not read robots.txt (%s); assuming allowed", e)
            rp.parse([])
        crawl_delay = rp.crawl_delay(self.s.user_agent)
        if crawl_delay and float(crawl_delay) > self._delay:
            log.info("robots.txt asks for crawl-delay %ss", crawl_delay)
            self._delay = float(crawl_delay)
        self._robots = rp

    def allowed(self, url: str) -> bool:
        return self._robots is None or self._robots.can_fetch(self.s.user_agent, url)

    def sitemaps_from_robots(self) -> list[str]:
        return list(self._robots.site_maps() or []) if self._robots else []

    # -- fetching -------------------------------------------------------
    def _cache_paths(self, url: str) -> tuple[Path, Path]:
        key = hashlib.sha1(url.encode()).hexdigest()
        return self.cache_dir / f"{key}.body", self.cache_dir / f"{key}.json"

    def get(self, url: str, *, max_bytes: int | None = None) -> Response:
        body_p, meta_p = self._cache_paths(url)
        if not self.s.refresh and body_p.exists() and meta_p.exists():
            meta = json.loads(meta_p.read_text())
            return Response(meta["url"], meta["status"], body_p.read_bytes(), meta["headers"], True)

        r = self._request(url, max_bytes=max_bytes)
        if r.status == 200:
            body_p.write_bytes(r.content)
            meta_p.write_text(
                json.dumps({"url": r.url, "status": r.status, "headers": r.headers, "requested": url})
            )
        return r

    def _wait(self) -> None:
        elapsed = time.monotonic() - self._last_request
        if elapsed < self._delay:
            time.sleep(self._delay - elapsed)
        self._last_request = time.monotonic()

    def _request(self, url: str, *, max_bytes: int | None = None) -> Response:
        attempt = 0
        while True:
            attempt += 1
            self._wait()
            try:
                with self.client.stream("GET", url) as r:
                    length = r.headers.get("content-length")
                    if max_bytes and length and int(length) > max_bytes:
                        log.info("Skipping %s (%s bytes > limit)", url, length)
                        return Response(str(r.url), 413, b"", dict(r.headers))
                    chunks, size = [], 0
                    for chunk in r.iter_bytes():
                        size += len(chunk)
                        if max_bytes and size > max_bytes:
                            log.info("Skipping %s (exceeds size limit)", url)
                            return Response(str(r.url), 413, b"", dict(r.headers))
                        chunks.append(chunk)
                    resp = Response(str(r.url), r.status_code, b"".join(chunks), dict(r.headers))
            except httpx.TransportError as e:
                if attempt > self.s.retries:
                    raise
                backoff = min(60.0, 2.0**attempt)
                log.warning("%s on %s, retrying in %.0fs", type(e).__name__, url, backoff)
                time.sleep(backoff)
                continue

            if resp.status in RETRY_STATUS and attempt <= self.s.retries:
                backoff = _retry_after(resp.headers) or min(60.0, 2.0**attempt)
                log.warning("HTTP %s on %s, retrying in %.0fs", resp.status, url, backoff)
                time.sleep(backoff)
                continue
            return resp

    def close(self) -> None:
        self.client.close()

    def __enter__(self) -> "PoliteClient":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


def _retry_after(headers: dict[str, str]) -> float | None:
    value = headers.get("retry-after")
    if not value:
        return None
    try:
        return min(300.0, float(value))
    except ValueError:
        try:
            dt = parsedate_to_datetime(value)
            return max(0.0, min(300.0, dt.timestamp() - time.time()))
        except (TypeError, ValueError):
            return None
