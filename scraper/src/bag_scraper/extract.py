"""Turn a BAG HTML page into clean Markdown plus metadata."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from urllib.parse import urlsplit

import trafilatura
from bs4 import BeautifulSoup, CData, Comment, Declaration, Doctype, NavigableString, ProcessingInstruction, Tag

from .config import LANGUAGES, is_document_url
from .discovery import normalize_url

# Containers that usually hold the page body, most specific first.
MAIN_SELECTORS = ["#main-content", "main", "[role=main]", "article", "#content", ".main-content"]

# Elements that are never useful content.
NOISE_SELECTORS = [
    "script", "style", "noscript", "template", "svg", "iframe", "form", "button",
    "header", "footer", "nav", "aside",
    "[role=navigation]", "[role=banner]", "[role=contentinfo]",
    ".breadcrumb", ".breadcrumbs", ".skip-link", ".skiplinks", ".visually-hidden",
    ".sr-only", "[class*=breadcrumb]", ".social-sharing", ".share", ".cookie", ".pagination",
]

LAST_MODIFIED_RX = re.compile(
    r"(?:Letzte Änderung|Dernière modification|Ultima modifica|Last modification|"
    r"Last updated|Stand)[:\s]*(\d{1,2}\.\d{1,2}\.\d{4})",
    re.IGNORECASE,
)


# Invisible characters that break words in titles (CSS uses soft hyphens everywhere).
INVISIBLE_RX = re.compile("[\u00ad\u200b\u200c\u200d\u2060\ufeff]")
# Toggle labels that are UI, not section titles.
TOGGLE_UI_RX = re.compile(
    r"^(alle (öffnen|schliessen)|tout (ouvrir|fermer)|apri tutt[io]|chiudi tutt[io]|open all|close all|"
    r"mehr (anzeigen|erfahren)|weniger anzeigen|menu|menü|suche|recherche|search)$",
    re.IGNORECASE,
)

# Collapsed accordions/tabs are often aria-hidden but hold real content: keep those.
CONTENT_TAGS = ["p", "li", "table", "h2", "h3", "h4", "h5", "h6", "dd"]
JSONLD_MODIFIED_RX = re.compile(r'"dateModified"\s*:\s*"([^"]+)"')


@dataclass
class Page:
    url: str
    lang: str
    title: str
    description: str
    breadcrumbs: list[str]
    last_modified: str | None
    text: str  # Markdown
    links: list[str] = field(default_factory=list)
    documents: list[dict] = field(default_factory=list)  # {"url", "label"}

    def to_dict(self) -> dict:
        return asdict(self)


def _lang(soup: BeautifulSoup, url: str, default_lang: str | None = None) -> str:
    first = urlsplit(url).path.strip("/").split("/", 1)[0].lower()
    if first in LANGUAGES:
        return first
    if default_lang:
        return default_lang
    html = soup.find("html")
    if html and html.get("lang"):
        return html["lang"].split("-")[0].lower()
    return ""


def _meta(soup: BeautifulSoup, *names: str) -> str:
    for n in names:
        el = soup.find("meta", attrs={"name": n}) or soup.find("meta", attrs={"property": n})
        if el and el.get("content"):
            return el["content"].strip()
    return ""


def _breadcrumbs(soup: BeautifulSoup) -> list[str]:
    nav = soup.select_one(
        "nav[aria-label*=readcrumb], nav[aria-label*=fil], .breadcrumb, .breadcrumbs, ol.breadcrumb, [class*=page-header__breadcrumbs]"
    )
    if not nav:
        return []
    items = [_clean_ws(li.get_text(" ")) for li in nav.find_all("li")]
    if not items:
        items = [_clean_ws(a.get_text(" ")) for a in nav.find_all("a")]
    items = [i for i in items if i and len(i) <= 80]
    # A "breadcrumb" with many entries is a site menu (e.g. the admin.ch header), not a path.
    return items if len(items) <= 8 else []


def _clean_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _inline(el: Tag | NavigableString) -> str:
    if isinstance(el, NavigableString):
        return re.sub(r"\s+", " ", str(el))  # source line breaks are not content
    if el.name == "br":
        return "\n"
    return "".join(_inline(c) for c in el.children)


def _table_md(table: Tag) -> str:
    rows = []
    for tr in table.find_all("tr"):
        cells = [_clean_ws(_inline(c)).replace("|", "\\|") for c in tr.find_all(["th", "td"])]
        if cells:
            rows.append(cells)
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    lines = ["| " + " | ".join(rows[0]) + " |", "|" + " --- |" * width]
    lines += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(lines)


def _to_markdown(root: Tag) -> str:
    blocks: list[str] = []

    def handle_list(lst: Tag, depth: int) -> None:
        for i, li in enumerate(lst.find_all("li", recursive=False), 1):
            # Sub-lists directly under this item (possibly wrapped in a div).
            nested = [n for n in li.find_all(["ul", "ol"]) if n.find_parent(["ul", "ol"]) is lst]
            for n in nested:
                n.extract()
            t = _clean_ws(li.get_text(" "))
            if t:
                bullet = f"{i}." if lst.name == "ol" else "-"
                blocks.append("  " * depth + f"{bullet} {t}")
            for n in nested:
                handle_list(n, depth + 1)

    def walk(el: Tag, list_depth: int = 0) -> None:
        for child in el.children:
            if isinstance(child, NavigableString):
                t = _clean_ws(str(child))
                if t:
                    blocks.append(t)
                continue
            if not isinstance(child, Tag):
                continue
            name = child.name
            if name in ("h1", "h2", "h3", "h4", "h5", "h6"):
                t = _clean_ws(child.get_text(" "))
                if t:
                    blocks.append("#" * int(name[1]) + " " + t)
            elif name in ("p", "figcaption", "blockquote", "dt", "dd", "summary"):
                t = "\n".join(_clean_ws(x) for x in _inline(child).split("\n"))
                t = t.strip()
                if t:
                    blocks.append(("> " + t) if name == "blockquote" else t)
            elif name in ("ul", "ol"):
                handle_list(child, list_depth)
            elif name == "table":
                md = _table_md(child)
                if md:
                    blocks.append(md)
            elif name in ("img", "picture", "video", "audio", "hr"):
                continue
            else:
                walk(child, list_depth)

    walk(root)
    # Merge consecutive list items into one block; separate everything else by blank lines.
    out: list[str] = []
    for b in blocks:
        if LAST_MODIFIED_RX.fullmatch(b.strip()):
            continue  # kept as metadata instead
        if out and re.match(r"^\s*(-|\d+\.) ", b) and re.match(r"^\s*(-|\d+\.) ", out[-1].split("\n")[-1]):
            out[-1] += "\n" + b
        else:
            out.append(b)
    text = "\n\n".join(out)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _promote_accordion_titles(root: Tag, soup: BeautifulSoup) -> None:
    """Turn accordion/tab toggles into headings so their sections keep a title.

    Levels come from the page's real headings (decided before any replacement),
    so a run of accordion items becomes siblings instead of an ever deeper chain.
    """
    todo: list[tuple[Tag, str, int]] = []
    for btn in root.select("[aria-controls], summary"):
        if btn.name in ("a", "input", "select") or btn.find(["p", "ul", "table", "h1", "h2", "h3", "h4"]):
            continue
        text = _clean_ws(btn.get_text(" "))
        if not text or len(text) > 200:
            continue
        if TOGGLE_UI_RX.match(text):
            todo.append((btn, "", 0))
            continue
        prev = btn.find_previous(["h1", "h2", "h3", "h4", "h5"])
        todo.append((btn, text, min(6, int(prev.name[1]) + 1) if prev else 3))
    for btn, text, level in todo:
        if btn.decomposed:
            continue
        if not text:
            btn.decompose()
            continue
        h = soup.new_tag(f"h{level}")
        h.string = text
        btn.replace_with(h)


def extract_page(
    html: str,
    url: str,
    headers: dict[str, str] | None = None,
    *,
    main_selectors: list[str] | tuple[str, ...] = (),
    noise_selectors: list[str] | tuple[str, ...] = (),
    default_lang: str | None = None,
) -> Page:
    html = INVISIBLE_RX.sub("", html.replace("&shy;", ""))
    soup = BeautifulSoup(html, "lxml")
    headers = headers or {}
    # HTML comments (Vue's <!--[-->), <?xml?> in inline SVG etc. are not text.
    for node in soup.find_all(
        string=lambda t: isinstance(t, (Comment, ProcessingInstruction, Declaration, Doctype, CData))
    ):
        node.extract()

    main = None
    for sel in [*main_selectors, *MAIN_SELECTORS]:
        main = soup.select_one(sel)
        if main:
            break
    main = main or soup.body or soup

    # Title: the h1 of the content area (site-wide headers often have their own h1).
    title = ""
    h1 = main.find("h1") or soup.find("h1")
    if h1:
        title = _clean_ws(h1.get_text(" "))
    if (not title or len(title) < 3) and soup.title:
        title = re.split(r"\s+[|–-]\s+", _clean_ws(soup.title.get_text()))[0]

    description = _meta(soup, "description", "og:description")
    breadcrumbs = _breadcrumbs(soup)

    last_modified = _meta(soup, "dcterms.modified", "article:modified_time", "last-modified", "DC.date.modified")
    if not last_modified:
        m = LAST_MODIFIED_RX.search(soup.get_text(" "))
        if m:
            last_modified = m.group(1)
    if not last_modified:
        m = JSONLD_MODIFIED_RX.search(html)
        if m:
            last_modified = m.group(1)
    # (The HTTP Last-Modified header is not used: CMS pages send the response time.)
    last_modified = last_modified or None

    # Collect links before removing navigation, so link-following still works.
    links, docs, seen = [], [], set()
    for a in soup.find_all("a", href=True):
        n = normalize_url(a["href"], base=url)
        if not n or n in seen:
            continue
        seen.add(n)
        if is_document_url(n):
            docs.append({"url": n, "label": _clean_ws(a.get_text(" ")) or n.rsplit("/", 1)[-1]})
        else:
            links.append(n)

    _promote_accordion_titles(main, soup)
    for sel in [*NOISE_SELECTORS, *noise_selectors]:
        for el in main.select(sel):
            el.decompose()
    for el in main.select("[aria-hidden=true]"):
        if not el.decomposed and not el.find(CONTENT_TAGS):
            el.decompose()
    text = _to_markdown(main)

    # Fallback for unexpected layouts: let trafilatura find the main text.
    if len(text) < 200:
        alt = trafilatura.extract(
            html, url=url, output_format="markdown", include_tables=True,
            include_formatting=True, include_links=False, favor_recall=True,
        )
        if alt and len(alt) > len(text):
            text = alt.strip()

    return Page(
        url=url,
        lang=_lang(soup, url, default_lang),
        title=title,
        description=description,
        breadcrumbs=breadcrumbs,
        last_modified=last_modified,
        text=text,
        links=links,
        documents=docs,
    )
