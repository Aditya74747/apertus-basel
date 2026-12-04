"""Split Markdown into heading-aware chunks for embeddings / RAG."""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass

HEADING_RX = re.compile(r"^(#{1,6})\s+(.*)$")
PAGE_MARK_RX = re.compile(r"^<!-- page (\d+) -->$")


@dataclass
class Chunk:
    id: str
    source_url: str
    source_type: str  # "page" or "document"
    lang: str
    title: str
    section: str  # heading path, e.g. "Krankenversicherung > Prämien"
    text: str  # chunk body
    text_for_embedding: str  # title + section + body, gives the vector context
    chunk_index: int
    last_modified: str | None = None
    page: int | None = None  # PDF page where the chunk starts

    def to_dict(self) -> dict:
        return asdict(self)


def _split_long(paragraph: str, max_chars: int) -> list[str]:
    """Split a single oversized paragraph on sentence boundaries."""
    if len(paragraph) <= max_chars:
        return [paragraph]
    sentences = re.split(r"(?<=[.!?;:])\s+", paragraph)
    out, buf = [], ""
    for s in sentences:
        while len(s) > max_chars:  # no sentence boundary at all: hard cut
            if buf:
                out.append(buf)
                buf = ""
            out.append(s[:max_chars])
            s = s[max_chars:]
        if buf and len(buf) + 1 + len(s) > max_chars:
            out.append(buf)
            buf = s
        else:
            buf = f"{buf} {s}".strip()
    if buf:
        out.append(buf)
    return out


def _sections(markdown: str, title: str) -> list[tuple[str, int | None, list[str]]]:
    """Group paragraphs under their heading path. Returns (section, pdf_page, paragraphs)."""
    stack: list[tuple[int, str]] = []
    sections: list[tuple[str, int | None, list[str]]] = []
    current: list[str] = []
    page: int | None = None
    section_page: int | None = None

    def path() -> str:
        names = [t for _, t in stack]
        if names and title and names[0] == title:
            names = names[1:]
        return " > ".join(names)

    def flush() -> None:
        nonlocal current
        if current:
            sections.append((path(), section_page, current))
        current = []

    for block in re.split(r"\n\s*\n", markdown):
        block = block.strip()
        if not block:
            continue
        lines = block.split("\n")
        m = PAGE_MARK_RX.match(lines[0])
        if m:
            page = int(m.group(1))
            if not current:
                section_page = page
            block = "\n".join(lines[1:]).strip()
            if not block:
                continue
        h = HEADING_RX.match(block)
        if h and "\n" not in block:
            flush()
            level = len(h.group(1))
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, h.group(2).strip()))
            section_page = page
            continue
        if not current:
            section_page = page
        current.append(block)
    flush()
    return sections


def chunk_markdown(
    markdown: str,
    *,
    url: str,
    title: str,
    lang: str,
    source_type: str = "page",
    last_modified: str | None = None,
    max_chars: int = 1500,
    overlap_chars: int = 200,
    min_chars: int = 40,
) -> list[Chunk]:
    chunks: list[Chunk] = []
    for section, page, paragraphs in _sections(markdown, title):
        pieces: list[str] = []
        for p in paragraphs:
            pieces.extend(_split_long(p, max_chars))

        bodies, buf = [], ""
        for p in pieces:
            if buf and len(buf) + 2 + len(p) > max_chars:
                bodies.append(buf)
                tail = buf[-overlap_chars:] if overlap_chars else ""
                # Start the overlap at a word boundary.
                if tail and " " in tail:
                    tail = tail.split(" ", 1)[1]
                buf = f"{tail}\n\n{p}" if tail and len(tail) + 2 + len(p) <= max_chars else p
            else:
                buf = f"{buf}\n\n{p}" if buf else p
        if buf:
            bodies.append(buf)

        for body in bodies:
            if len(body) < min_chars and not section:
                continue
            header = title + (f" > {section}" if section else "")
            idx = len(chunks)
            cid = hashlib.sha1(f"{url}#{idx}".encode()).hexdigest()[:16]
            chunks.append(
                Chunk(
                    id=cid,
                    source_url=url,
                    source_type=source_type,
                    lang=lang,
                    title=title,
                    section=section,
                    text=body,
                    text_for_embedding=f"{header}\n\n{body}",
                    chunk_index=idx,
                    last_modified=last_modified,
                    page=page,
                )
            )
    return chunks
