"""Text extraction for downloaded documents (PDFs)."""

from __future__ import annotations

import io
import logging
import re

from pypdf import PdfReader

log = logging.getLogger(__name__)


def pdf_to_text(data: bytes) -> tuple[str, dict]:
    """Return (text, metadata). Pages are separated by a '<!-- page N -->' marker."""
    reader = PdfReader(io.BytesIO(data))
    parts = []
    for i, page in enumerate(reader.pages, 1):
        try:
            t = page.extract_text() or ""
        except Exception as e:  # pypdf can fail on odd pages; keep the rest
            log.debug("page %d: %s", i, e)
            t = ""
        t = re.sub(r"[ \t]+", " ", t)
        t = re.sub(r"-\n(?=[a-zäöü])", "", t)  # join words hyphenated across lines
        t = re.sub(r"\n{3,}", "\n\n", t).strip()
        if t:
            parts.append(f"<!-- page {i} -->\n{t}")
    meta = {}
    if reader.metadata:
        meta = {
            "title": reader.metadata.title or "",
            "author": reader.metadata.author or "",
            "modified": str(reader.metadata.modification_date or ""),
        }
    meta["pages"] = len(reader.pages)
    return "\n\n".join(parts), meta
