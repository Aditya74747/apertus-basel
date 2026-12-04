"""A tiny local imitation of bag.admin.ch, served over HTTP for end-to-end tests."""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest


def make_pdf(lines: list[str]) -> bytes:
    """Build a minimal one-page PDF with the given text lines."""
    stream = "BT /F1 12 Tf 72 720 Td 14 TL " + " ".join(f"({l}) Tj T*" for l in lines) + " ET"
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        "/Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{o:010d} 00000 n \n" for o in offsets).encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


def page(title: str, body: str, lang: str = "de") -> str:
    return f"""<!DOCTYPE html>
<html lang="{lang}"><head><title>{title} | BAG</title>
<meta name="description" content="Infos zu {title}"></head>
<body>
<header id="main-header"><nav><a href="/de">Startseite</a> <a href="/de/kontakt">Kontakt</a>
<a href="/fr/assurance-maladie">FR</a></nav></header>
<nav aria-label="Breadcrumb"><ol><li><a href="/de">Startseite</a></li><li>{title}</li></ol></nav>
<main id="main-content">
<h1>{title}</h1>
{body}
<p>Letzte Änderung 15.10.2026</p>
</main>
<footer><p>Bundesamt für Gesundheit BAG, Schwarzenburgstrasse 157</p></footer>
<script>var tracking = 1;</script>
</body></html>"""


PAGES = {
    "/de": page("Startseite", '<p>Willkommen beim BAG.</p><a href="/de/krankenversicherung">KV</a>'),
    "/de/krankenversicherung": page(
        "Krankenversicherung",
        """<p>Die obligatorische Krankenpflegeversicherung (OKP) ist für alle Personen
        mit Wohnsitz in der Schweiz obligatorisch.</p>
        <h2>Begriffe</h2>
        <ul><li>Franchise: fester Betrag pro Jahr<ul><li>Mindestens 300 Franken</li></ul></li>
        <li>Selbstbehalt: 10 Prozent der Kosten</li></ul>
        <h2>Prämien</h2>
        <table><tr><th>Region</th><th>Prämie</th></tr><tr><td>1</td><td>400 CHF</td></tr></table>
        <p>Siehe <a href="/de/krankenversicherung-das-wichtigste-in-kuerze">Das Wichtigste</a>
        und das <a href="/dam/bag/de/dokumente/kv/merkblatt.pdf">Merkblatt (PDF)</a>.</p>""",
    ),
    "/de/krankenversicherung-das-wichtigste-in-kuerze": page(
        "Krankenversicherung: Das Wichtigste in Kürze",
        "<p>" + "Die Grundversicherung deckt Leistungen bei Krankheit, Unfall und Mutterschaft. " * 40 + "</p>"
        '<p><a href="/de/geheim">intern</a> <a href="/de/hidden-from-sitemap">mehr</a></p>',
    ),
    "/de/hidden-from-sitemap": page("Nur über Links erreichbar", "<p>Diese Seite steht nicht in der Sitemap, aber sie hat genug Text um gespeichert zu werden.</p>"),
    "/de/geheim": page("Geheim", "<p>Darf nicht gecrawlt werden.</p>"),
    "/de/kontakt": page("Kontakt", "<p>Kontaktformular und Adresse des Bundesamts.</p>"),
    "/fr/assurance-maladie": page("Assurance-maladie", "<p>Texte français.</p>", lang="fr"),
}

PDF = make_pdf(["Merkblatt Krankenversicherung", "Die Franchise betraegt mindestens 300 Franken."])


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # keep pytest output quiet
        pass

    def do_GET(self):
        base = f"http://{self.headers['Host']}"
        path = self.path.split("?")[0]
        if path == "/robots.txt":
            return self._send(f"User-agent: *\nDisallow: /de/geheim\nSitemap: {base}/sitemap.xml\n", "text/plain")
        if path == "/sitemap.xml":
            return self._send(
                '<?xml version="1.0"?><sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                f"<sitemap><loc>{base}/sitemap/de.xml</loc></sitemap>"
                f"<sitemap><loc>{base}/sitemap/fr.xml</loc></sitemap></sitemapindex>",
                "application/xml",
            )
        if path.startswith("/sitemap/"):
            lang = path.rsplit("/", 1)[-1].split(".")[0]
            urls = [p for p in PAGES if p.startswith(f"/{lang}") and p not in ("/de/hidden-from-sitemap",)]
            locs = "".join(f"<url><loc>{base}{u}/</loc></url>" for u in urls)
            return self._send(
                f'<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{locs}</urlset>',
                "application/xml",
            )
        if path == "/dam/bag/de/dokumente/kv/merkblatt.pdf":
            return self._send(PDF, "application/pdf")
        if path.rstrip("/") in PAGES:
            return self._send(PAGES[path.rstrip("/")], "text/html; charset=utf-8")
        self._send("not found", "text/plain", 404)

    def _send(self, body, ctype, status=200):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@pytest.fixture(scope="session")
def site():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


@pytest.fixture(autouse=True)
def no_proxy(monkeypatch):
    # The test server is local; never route it through a proxy.
    for var in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        monkeypatch.delenv(var, raising=False)
