import json

from bag_scraper.chunking import chunk_markdown
from bag_scraper.cli import main
from bag_scraper.config import Settings
from bag_scraper.discovery import normalize_url
from bag_scraper.extract import extract_page

from conftest import PAGES


def read_jsonl(path):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def test_normalize_url():
    assert normalize_url("/de/x/#top", "https://www.BAG.admin.ch/de") == "https://www.bag.admin.ch/de/x"
    assert normalize_url("mailto:a@b.ch") is None
    assert normalize_url("https://x.ch/a?utm=1") == "https://x.ch/a"


def test_url_filters():
    s = Settings(languages=("de",), include=["krankenversicherung"])
    assert s.url_allowed("https://www.bag.admin.ch/de/krankenversicherung")
    assert not s.url_allowed("https://www.bag.admin.ch/de/kontakt")
    assert not s.url_allowed("https://www.bag.admin.ch/fr/krankenversicherung")
    assert not s.url_allowed("https://example.com/de/krankenversicherung")
    assert s.url_allowed("https://www.bag.admin.ch/dam/bag/de/x.pdf")  # documents pass include


def test_extract_page_strips_chrome_and_keeps_structure():
    url = "https://www.bag.admin.ch/de/krankenversicherung"
    p = extract_page(PAGES["/de/krankenversicherung"], url)
    assert p.title == "Krankenversicherung"
    assert p.lang == "de"
    assert p.breadcrumbs == ["Startseite", "Krankenversicherung"]
    assert p.last_modified == "15.10.2026"
    assert "## Begriffe" in p.text
    assert "- Franchise: fester Betrag pro Jahr\n  - Mindestens 300 Franken" in p.text
    assert "| Region | Prämie |" in p.text
    assert "Schwarzenburgstrasse" not in p.text  # footer removed
    assert "tracking" not in p.text  # scripts removed
    assert "Kontakt" not in p.text  # header nav removed
    assert any(d["url"].endswith("merkblatt.pdf") for d in p.documents)
    assert "https://www.bag.admin.ch/de/krankenversicherung-das-wichtigste-in-kuerze" in p.links


def test_chunking_keeps_heading_path_and_size():
    md = "# T\n\nIntro text here that is long enough to keep as a chunk.\n\n## A\n\n" + ("Satz eins. " * 300) + "\n\n### B\n\nKurz."
    chunks = chunk_markdown(md, url="u", title="T", lang="de", max_chars=500, overlap_chars=50)
    assert all(len(c.text) <= 500 for c in chunks)
    assert chunks[0].section == ""
    assert {c.section for c in chunks} >= {"A", "A > B"}
    assert chunks[-1].text_for_embedding.startswith("T > A > B")
    assert len({c.id for c in chunks}) == len(chunks)


def test_end_to_end_crawl(site, tmp_path):
    out = tmp_path / "data"
    rc = main([
        "crawl", "--base-url", site, "--out", str(out), "--lang", "de",
        "--preset", "health-insurance", "--follow", "1", "--documents", "--delay", "0",
    ])
    assert rc == 0
    pages = {p["url"].removeprefix(site): p for p in read_jsonl(out / "pages.jsonl")}
    # From the sitemap (filtered to health insurance, German only):
    assert "/de/krankenversicherung" in pages
    assert "/de/krankenversicherung-das-wichtigste-in-kuerze" in pages
    assert "/de/kontakt" not in pages and "/fr/assurance-maladie" not in pages
    # robots.txt is respected; the page reachable only by link is filtered by --preset.
    assert "/de/geheim" not in pages

    docs = read_jsonl(out / "documents.jsonl")
    assert len(docs) == 1 and "Franchise betraegt mindestens 300" in docs[0]["text"]
    assert (out / docs[0]["file"]).exists()

    chunks = read_jsonl(out / "chunks.jsonl")
    assert any(c["source_type"] == "document" for c in chunks)
    assert any(c["section"] == "Begriffe" for c in chunks)
    assert len(list((out / "markdown").glob("*.md"))) == len(pages)
    stats = json.loads((out / "crawl_stats.json").read_text())
    assert stats["pages_saved"] == len(pages)


def test_follow_links_without_filter_and_cache(site, tmp_path):
    out = tmp_path / "data"
    args = ["crawl", "--base-url", site, "--out", str(out), "--follow", "2", "--delay", "0", "--all-pages"]
    main(args)
    urls = {p["url"].removeprefix(site) for p in read_jsonl(out / "pages.jsonl")}
    assert "/de/hidden-from-sitemap" in urls  # found by following links
    assert "/de/geheim" not in urls  # disallowed by robots.txt
    # Second run is served from cache and gives the same result.
    main(args)
    assert {p["url"].removeprefix(site) for p in read_jsonl(out / "pages.jsonl")} == urls


def test_collapsed_accordion_content_is_kept():
    html = """<html lang="de"><body><main>
    <h1>Kosten</h1><h2>Was Sie bezahlen</h2>
    <div class="accordion"><button aria-expanded="false" aria-controls="a1">Franchise</button>
    <div id="a1" aria-hidden="true"><p>Die Franchise beträgt mindestens 300 Franken pro Jahr.</p></div></div>
    <span aria-hidden="true">icon</span></main></body></html>"""
    p = extract_page(html, "https://www.ch.ch/de/kosten")
    assert "### Franchise" in p.text
    assert "mindestens 300 Franken" in p.text
    assert "icon" not in p.text


def test_unprefixed_paths_use_default_language_and_www_is_same_site():
    s = Settings(base_url="https://om-kv.ch", languages=("de",), default_lang="de")
    assert s.url_allowed("https://www.om-kv.ch/angebot")
    assert not s.url_allowed("https://om-kv.ch/fr/offre")
    assert not Settings(base_url="https://om-kv.ch", languages=("de",)).url_allowed("https://om-kv.ch/angebot")


def test_build_rag_merges_sites_dedupes_and_cites(site, tmp_path):
    from bag_scraper.rag import build_rag

    data = tmp_path / "data"
    main(["crawl", "--base-url", site, "--out", str(data / "bag"), "--follow", "1",
          "--documents", "--delay", "0"])
    m = build_rag(data, data / "rag")
    chunks = read_jsonl(data / "rag" / "chunks.jsonl")
    assert m["chunks"] == len(chunks) > 0
    assert len({c["text"] for c in chunks}) == len(chunks)
    c = next(c for c in chunks if "Franchise" in c["text"] and c["type"] == "page")
    assert c["publisher"] == "Bundesamt für Gesundheit (BAG)" and c["authority"] == "authority"
    assert "deductible" in c["topics"]
    assert c["context"].startswith("Quelle: Bundesamt für Gesundheit (BAG)")
    assert c["last_modified"] == "2026-10-15"
    assert (data / "rag" / "sources.jsonl").exists() and any((data / "rag" / "corpus" / "bag").iterdir())


def test_tiers_keep_proposals_out_of_core():
    from bag_scraper.rag import _doc_title, _tier

    law = "https://www.fedlex.admin.ch/eli/cc/1995/3867_3867_3867/de#art_103"
    assert _tier("fedlex", law, [], "") == "core"
    assert _tier("bag", "https://www.bag.admin.ch/de/franchise", ["deductible"], "") == "core"
    # A dispatch about raising the franchise is a proposal, not the current rule.
    assert _tier("bag", "https://www.bag.admin.ch/dam/x/Botschaft.pdf", ["deductible"], "",
                 kind="document", title="Botschaft zur Änderung des KVG") == "background"
    assert _tier("bag", "https://www.bag.admin.ch/dam/x/merkblatt.pdf", ["deductible"], "",
                 kind="document", title="Merkblatt Franchise") == "extended"
    assert _doc_title({"url": "u/x.pdf", "label": "Faktenblatt Kostenbeteiligung (PDF, 200 kB)",
                       "pdf": {"title": "Dokumentvorlage Botschaftstext"}}) == "Faktenblatt Kostenbeteiligung"


def test_fedlex_article_parsing():
    from bag_scraper.fedlex import parse_articles

    html = """<html><body><section><h3>3. Abschnitt: Kostenbeteiligung</h3><div>
    <article id="art_64"><h6><a><b>Art. 64</b></a></h6><div class="collapseable">
    <p><sup>1</sup> Die Versicherten beteiligen sich an den Kosten.<sup><a href="#fn-1">246</a></sup></p>
    <dl><dt>a.</dt><dd>einem festen Jahresbetrag (Franchise);</dd></dl>
    <p>Fassung gemäss Ziff. I der V vom 1. Jan. 2020.</p></div></article></div></section></body></html>"""
    [p] = parse_articles(html, "KVG", "de", "2026-07-01")
    assert p.title == "Art. 64 KVG – Kostenbeteiligung"
    assert p.url.endswith("/de#art_64")
    assert "- a. einem festen Jahresbetrag (Franchise);" in p.text
    assert "246" not in p.text and "Fassung gemäss" not in p.text


def test_curation_keeps_consumer_material_and_drops_specialist_pdfs():
    from bag_scraper.curation import review

    text = "Die Franchise ist der Betrag, den Sie selbst bezahlen. " * 20

    def doc(url, title, t=text):
        return {"url": url, "type": "document", "title": title, "description": "", "text": t, "lang": "de"}

    def page(url, t=text):
        return {"url": url, "type": "page", "title": "x", "description": "", "text": t, "lang": "de"}

    # Consumer guides and fact sheets stay; drug lists, letters to insurers and reports go.
    assert review("bag", doc("https://www.bag.admin.ch/dam/de/x/ratgeber.pdf",
                             "Die obligatorische Krankenversicherung (Ratgeber)"))[0]
    assert not review("bag", doc("https://www.bag.admin.ch/dam/de/x/sl.pdf", "Spezialitätenliste Nachtrag"))[0]
    assert not review("bag", doc("https://www.bag.admin.ch/dam/de/x/l.pdf",
                                 "Lettre d'information sur la quote-part différenciée"))[0]
    assert not review("bag", doc("https://www.bag.admin.ch/dam/de/x/r.pdf", "Faktenblatt: Franchisen",
                                 "x" * 200_000))[0]  # too long
    # CSS: basic-insurance sheets by document number; supplementary-insurance terms go.
    assert review("css", doc("https://www.css.ch/content/dam/css/fr/documents/96_f_calcul.pdf", "Calcul"))[0]
    assert not review("css", doc("https://www.css.ch/content/dam/css/de/documents/avb/519_d_avb_hausrat.pdf",
                                 "AVB Hausratversicherung"))[0]
    # BAG pages: specialist topics go, consumer pages (incl. the drug cost-share page) stay.
    assert not review("bag", page("https://www.bag.admin.ch/de/tardoc-und-ambulante-pauschalen"))[0]
    assert review("bag", page("https://www.bag.admin.ch/de/differenzierter-selbstbehalt-bei-arzneimitteln"))[0]
    assert review("bag", page("https://www.bag.admin.ch/de/krankenversicherung-praemien-und-kostenbeteiligung"))[0]
    # Table dumps fail the quality check; law is always kept.
    assert not review("bag", page("https://www.bag.admin.ch/de/x", "1 2 3 4 5 6 7 8 9 0\n" * 100))[0]
    assert review("fedlex", page("https://www.fedlex.admin.ch/eli/cc/1995/3867_3867_3867/de#art_103"))[0]


def test_curated_answers_become_core_chunks_citing_official_sources(site, tmp_path):
    from bag_scraper.rag import build_rag

    data, curated = tmp_path / "data", tmp_path / "curated"
    main(["crawl", "--base-url", site, "--out", str(data / "bag"), "--follow", "1", "--delay", "0"])
    curated.mkdir()
    (curated / "answers_de.md").write_text(
        "---\ntitle: Behandlung im Dezember, Rechnung im Januar\nlang: de\n"
        "source: Art. 103 KVV | https://www.fedlex.admin.ch/eli/cc/1995/3867_3867_3867/de#art_103\n---\n"
        "Massgebend für Franchise und Selbstbehalt ist das Behandlungsdatum, nicht das Rechnungsdatum.\n\n"
        "---\ntitle: Zweite Antwort\nlang: fr\nsource: CSS | https://www.css.ch/fr/x.html\n---\n"
        "La date du traitement est déterminante pour la franchise et la quote-part.\n",
        encoding="utf-8")
    (curated / "README.md").write_text("# not an answer\n", encoding="utf-8")
    build_rag(data, data / "rag", curated_dir=curated)
    rows = [c for c in read_jsonl(data / "rag" / "chunks.jsonl") if c["site"] == "curated"]
    assert len(rows) == 2 and all(c["tier"] == "core" for c in rows)
    dec = next(c for c in rows if "Dezember" in c["title"])
    assert dec["url"].endswith("#art_103") and "Quellen: Art. 103 KVV" in dec["citation"]
    assert (data / "rag" / "curation.md").exists() and (data / "rag" / "curation.jsonl").exists()


def test_publish_copies_the_bot_files_and_law_articles_get_their_own_markdown(site, tmp_path):
    import pytest

    from bag_scraper.rag import _slug, build_rag, publish

    law = "https://www.fedlex.admin.ch/eli/cc/1995/3867_3867_3867/de#art_"
    assert _slug(law + "103") != _slug(law + "104")
    assert _slug("curated://answers_de/3") != _slug("curated://answers_fr/3")

    data = tmp_path / "data"
    main(["crawl", "--base-url", site, "--out", str(data / "bag"), "--follow", "1", "--delay", "0"])
    build_rag(data, data / "rag")
    out = tmp_path / "knowledge"
    copied = publish(data / "rag", out)
    assert "chunks.jsonl" in copied and (out / "corpus").is_dir() and (out / "README.md").exists()
    assert not list(out.glob("chunks.de.jsonl")) and not (out / "curation.jsonl").exists()
    publish(data / "rag", out)  # replacing an existing knowledge folder is fine
    other = tmp_path / "src"
    (other / "x.py").parent.mkdir()
    (other / "x.py").write_text("code", encoding="utf-8")
    with pytest.raises(FileExistsError):
        publish(data / "rag", other)  # never wipe a folder that is not a knowledge base
