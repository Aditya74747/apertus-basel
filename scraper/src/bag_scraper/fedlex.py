"""Federal health-insurance law from Fedlex (KVG, KVV, KLV), one source per article.

fedlex.admin.ch is a JavaScript app, but the consolidated texts are published as
plain HTML files. We ask the official SPARQL endpoint for the newest version that
is already in force, download it (cached, rate-limited) and split it into articles.
Each article becomes one "page" record in data/fedlex/pages.jsonl, in the same
format as the crawled sites, so `build-rag` picks it up like any other source.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
from bs4 import BeautifulSoup, Tag

from .config import Settings
from .crawler import _write_markdown, build_chunks
from .extract import Page, _clean_ws, _to_markdown
from .http import PoliteClient

log = logging.getLogger(__name__)

SPARQL = "https://fedlex.data.admin.ch/sparqlendpoint"
LANG_URI = {"de": "DEU", "fr": "FRA", "it": "ITA", "en": "ENG"}

# abbreviation per language, SR number, ELI path, full title (de).
ACTS = {
    "KVG": {
        "sr": "832.10", "eli": "eli/cc/1995/1328_1328_1328",
        "abbr": {"de": "KVG", "fr": "LAMal", "it": "LAMal", "en": "HIA"},
        "name": "Bundesgesetz über die Krankenversicherung (KVG)",
    },
    "KVV": {
        "sr": "832.102", "eli": "eli/cc/1995/3867_3867_3867",
        "abbr": {"de": "KVV", "fr": "OAMal", "it": "OAMal", "en": "HIO"},
        "name": "Verordnung über die Krankenversicherung (KVV)",
    },
    "KLV": {
        "sr": "832.112.31", "eli": "eli/cc/1995/4964_4964_4964",
        "abbr": {"de": "KLV", "fr": "OPAS", "it": "OPre", "en": "HCBO"},
        "name": "Krankenpflege-Leistungsverordnung (KLV)",
    },
}

# Amendment-history footnotes ("Fassung gemäss Ziff. I der V vom ...") are not rules.
AMENDMENT_NOTE_RX = re.compile(
    r"^(Fassung gemäss|Eingefügt durch|Aufgehoben durch|Berichtigung|Siehe auch|Teilweise in Kraft|"
    r"Ausdruck gemäss|Die Änderung gemäss|Nouvelle teneur|Introduit par|Abrogé par|Rectifi|Voir aussi|"
    r"Nuovo testo|Introdotto dal|Abrogato dal|Rettifica|Vedi anche|Correzione)",
    re.IGNORECASE,
)

QUERY = """
PREFIX jolux: <http://data.legilux.public.lu/resource/ontology/jolux#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
SELECT ?date ?file WHERE {{
  ?cons jolux:isMemberOf <https://fedlex.data.admin.ch/{eli}> ;
        jolux:dateApplicability ?date ;
        jolux:isRealizedBy ?expr .
  ?expr jolux:language <http://publications.europa.eu/resource/authority/language/{lang}> ;
        jolux:isEmbodiedBy ?manif .
  ?manif jolux:userFormat <https://fedlex.data.admin.ch/vocabulary/user-format/html> ;
         jolux:isExemplifiedBy ?file .
  FILTER(?date <= "{today}"^^xsd:date)
}} ORDER BY DESC(?date) ?file LIMIT 5
"""


def latest_html(eli: str, lang: str, today: date | None = None) -> tuple[str, str] | None:
    """(consolidation date, HTML file URL) of the newest version in force."""
    q = QUERY.format(eli=eli, lang=LANG_URI[lang], today=(today or date.today()).isoformat())
    r = httpx.post(SPARQL, data={"query": q}, headers={"Accept": "application/sparql-results+json"},
                   timeout=90)
    r.raise_for_status()
    rows = r.json()["results"]["bindings"]
    if not rows:
        return None
    # Several HTML files can exist for one date (re-publications): take the highest number.
    best_date = rows[0]["date"]["value"]
    files = sorted((b["file"]["value"] for b in rows if b["date"]["value"] == best_date),
                   key=lambda u: int(re.search(r"-(\d+)\.html$", u).group(1)) if re.search(r"-(\d+)\.html$", u) else 0)
    return best_date, files[-1]


def _section_path(article: Tag) -> list[str]:
    path = []
    for sec in article.find_parents("section"):
        h = sec.find(["h1", "h2", "h3", "h4", "h5"], recursive=False)
        if h:
            path.append(_clean_ws(h.get_text(" ")))
    return list(reversed(path))


def parse_articles(html: str, act_key: str, lang: str, version: str) -> list[Page]:
    act = ACTS[act_key]
    abbr = act["abbr"][lang]
    soup = BeautifulSoup(html, "lxml")
    # Footnote references (<sup><a href="#fn-...">246</a></sup>) are noise inside the text.
    for a in soup.select('sup > a[href^="#fn"]'):
        a.parent.decompose()
    # Lettered lists (<dl><dt>a.</dt><dd>text</dd>) -> "- a. text" list items.
    for dl in soup.find_all("dl"):
        ul = soup.new_tag("ul")
        for dt in dl.find_all("dt", recursive=False):
            dd = dt.find_next_sibling("dd")
            li = soup.new_tag("li")
            li.string = f"{_clean_ws(dt.get_text(' '))} {_clean_ws(dd.get_text(' ')) if dd else ''}".strip()
            ul.append(li)
        dl.replace_with(ul)
    pages = []
    for art in soup.select("article[id^=art_]"):
        head = art.find("h6") or art.find(["h5", "h4"])
        label = _clean_ws(head.get_text(" ")) if head else art["id"]
        body_el = art.find("div", class_="collapseable") or art
        if head:
            head.decompose()
        body = "\n\n".join(
            b for b in _to_markdown(body_el).split("\n\n") if not AMENDMENT_NOTE_RX.match(b)
        )
        if not body or re.fullmatch(r"[\s…\.]*(Aufgehoben|Abrogé|Abrogato|Repealed).*", body, re.I | re.S):
            continue  # repealed articles
        path = _section_path(art)
        # "Art. 103 Franchise" -> number + own subject; "Art. 64" alone -> section title as subject.
        m = re.match(r"((?:Art\.|Art)\s*[\w]+)\s*(.*)", label)
        number, subject = (m.group(1), m.group(2)) if m else (label, "")
        if not subject and path:
            subject = re.sub(
                r"^(?:[\w.]+\s*)?(Abschnitt|Kapitel|Titel|Section|Chapitre|Titre|Capitolo|Sezione)\s*[\w.]*\s*:?\s*",
                "", path[-1], flags=re.I,
            )
        title = f"{number} {abbr}" + (f" – {subject}" if subject else "")
        anchor = art["id"]
        url = f"https://www.fedlex.admin.ch/{act['eli']}/{lang}#{anchor}"
        pages.append(Page(
            url=url, lang=lang, title=title,
            description=f"SR {act['sr']} {act['name']}, Stand {version}",
            breadcrumbs=[f"SR {act['sr']} {abbr}", *path],
            last_modified=version, text=f"# {title}\n\n{body}",
        ))
    return pages


def fetch_law(out_dir: Path, languages: tuple[str, ...] = ("de", "fr", "it"),
              acts: tuple[str, ...] = tuple(ACTS), delay: float = 1.0, refresh: bool = False) -> int:
    out_dir = Path(out_dir)
    (out_dir / "markdown").mkdir(parents=True, exist_ok=True)
    (out_dir / "site.json").write_text(json.dumps({
        "site": "fedlex", "source_name": "Fedlex – Systematische Rechtssammlung des Bundes",
        "source_kind": "authority", "base_url": "https://www.fedlex.admin.ch",
        "languages": list(languages), "default_lang": None,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    settings = Settings(base_url="https://fedlex.data.admin.ch", out_dir=out_dir, delay=delay,
                        refresh=refresh, languages=languages)
    n = 0
    now = datetime.now(timezone.utc).isoformat()
    with PoliteClient(settings) as client, open(out_dir / "pages.jsonl", "w", encoding="utf-8") as f:
        for key in acts:
            for lang in languages:
                found = latest_html(ACTS[key]["eli"], lang)
                if not found:
                    log.warning("No %s text for %s", lang, key)
                    continue
                version, file_url = found
                r = client.get(file_url)
                if r.status != 200:
                    log.warning("HTTP %s for %s", r.status, file_url)
                    continue
                pages = parse_articles(r.text, key, lang, version)
                log.info("%s (%s, Stand %s): %d articles", key, lang, version, len(pages))
                for p in pages:
                    rec = p.to_dict() | {"fetched_at": now, "depth": 0, "site": "fedlex",
                                         "source_name": "Fedlex", "source_kind": "authority"}
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    _write_markdown(out_dir / "markdown", p, now)
                    n += 1
    (out_dir / "documents.jsonl").write_text("", encoding="utf-8")
    build_chunks(out_dir)
    return n
