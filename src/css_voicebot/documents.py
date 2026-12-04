"""Read text PDFs (e.g. the synthetic sample bills), remove personal data, recognise and check bills.

**No photos, no images, no OCR.** Photos of real bills or letters are personal health data, which the
challenge rules (and Swiss data protection) do not allow the prototype to process. Only PDFs with
embedded text are accepted, checked by content (not file name); scanned PDFs are refused.
The UI offers the synthetic sample bills with one tap, so the demo needs no upload at all.

Text is read locally with pypdf. `redact()` still strips names, insurance numbers and addresses
before any text reaches the language model, and nothing is stored.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .calculator import CostSplit, split_bill

MAX_PDF_PAGES = 5
MAX_CHARS_FOR_MODEL = 3500


@dataclass
class Document:
    name: str
    text: str                  # redacted text (safe to send to the model)
    method: str                # pdf-text (images and scans are not accepted)
    removed: list[str] = field(default_factory=list)  # what kind of personal data was removed
    bill: "Bill | None" = None

    @property
    def is_empty(self) -> bool:
        return len(re.sub(r"\W", "", self.text)) < 20


# --------------------------------------------------------------------------- text extraction

class DocumentRejected(ValueError):
    """The file may not be processed (image, scan, not a PDF). The message is shown to the user."""


def extract_text(path: str | Path) -> tuple[str, str]:
    """(text, method) of a text PDF. Images and scanned PDFs are rejected on purpose (data protection)."""
    path = Path(path)
    with open(path, "rb") as f:
        head = f.read(5)
    if head != b"%PDF-":  # check the content, so a renamed photo is refused too
        raise DocumentRejected("not_pdf")
    import pypdf

    reader = pypdf.PdfReader(str(path))
    if len(reader.pages) > MAX_PDF_PAGES:
        raise DocumentRejected("too_long")
    text = "\n".join((p.extract_text() or "") for p in reader.pages)
    if len(re.sub(r"\W", "", text)) < 50:
        raise DocumentRejected("scan")  # a scan is a photo inside a PDF: not processed
    return text, "pdf-text"


# --------------------------------------------------------------------------- personal data

# Labels whose value is personal data; spaces optional (PDF text extraction sometimes drops them).
NAME_LABELS = r"(versicherte\s*person|patient(?:in)?|name|nom|assure(?:e)?|personne\s*assuree|cognome)"
ID_LABELS = (r"(versicherten\s*-?\s*nr\.?|versichertennummer|versicherten\s*-?\s*nummer|ahv\s*-?\s*nr\.?|avs|"
             r"n[o°]\s*d.assure|numero\s*d.assure|kundennummer|policen\s*-?\s*nr\.?|police|geburtsdatum|"
             r"date\s*de\s*naissance|data\s*di\s*nascita|adresse|address)")
STREET = re.compile(r"^.*\b\w+(strasse|str\.|gasse|weg|platz|allee|rue|chemin|avenue|via)\s*\d+\w?\b.*$",
                    re.IGNORECASE | re.MULTILINE)
# Swiss postcode + town, also without a space ("4000Musterstadt"); not "1200 Franken".
POSTCODE_LINE = re.compile(
    r"\b(?:CH-)?[1-9]\d{3}\s?(?!Franken|Franke|Francs?\b|Franchise|Fr\b|CHF|Total|Konsultation)"
    r"[A-ZÄÖÜ][a-zäöüéè]{2,}(?:[ -][A-ZÄÖÜ][a-zäöüéè]+)?"
)
AHV_NUMBER = re.compile(r"\b756[.\s]?\d{4}[.\s]?\d{4}[.\s]?\d{2}\b")


def redact(text: str) -> tuple[str, list[str]]:
    """Remove personal data. Returns (clean text, kinds removed)."""
    removed = []
    names = set()
    for m in re.finditer(NAME_LABELS + r"\s*:\s*([^\n]{2,60})", text, re.IGNORECASE):
        names.add(m.group(2).strip())
    if names:
        removed.append("Name")
        for n in sorted(names, key=len, reverse=True):
            text = re.sub(re.escape(n), "[Name entfernt]", text)
            text = re.sub(re.escape(n.replace(" ", "")), "[Name entfernt]", text)  # written without spaces
    text, k = re.subn(ID_LABELS + r"\s*:?\s*[^\n]*", r"\1: [entfernt]", text, flags=re.IGNORECASE)
    if k:
        removed.append("Versicherten-/Personennummer")
    text, k1 = STREET.subn("[Adresse entfernt]", text)
    text, k2 = POSTCODE_LINE.subn("[Adresse entfernt]", text)
    if k1 or k2:
        removed.append("Adresse")
    text, k = AHV_NUMBER.subn("[AHV-Nr. entfernt]", text)
    if k:
        removed.append("AHV-Nummer")
    return text, removed


# --------------------------------------------------------------------------- bills

AMT = r"(\d{1,3}(?:['’`]\d{3})*[.,]\d{2})"


def _chf(s: str) -> float:
    return float(re.sub(r"['’`]", "", s).replace(",", "."))


@dataclass
class BillLine:
    label: str
    amount: float
    franchise: float
    selbstbehalt: float
    insurer: float


@dataclass
class Bill:
    lines: list[BillLine]
    franchise: float | None = None              # yearly franchise (e.g. "von CHF 500.00")
    franchise_used_after: float | None = None   # franchise used in the year incl. this bill
    sb_used_after: float | None = None
    sb_cap: float | None = None

    @property
    def total(self) -> float:
        return round(sum(l.amount for l in self.lines), 2)

    def printed(self) -> tuple[float, float, float]:
        return (round(sum(l.franchise for l in self.lines), 2), round(sum(l.selbstbehalt for l in self.lines), 2),
                round(sum(l.insurer for l in self.lines), 2))

    def recompute(self) -> CostSplit | None:
        """Our calculator on the same lines, starting from what was already paid before this bill."""
        if self.franchise is None:
            return None
        f_printed, sb_printed, _ = self.printed()
        used_before = max(0.0, (self.franchise_used_after or f_printed) - f_printed)
        sb_before = max(0.0, (self.sb_used_after or sb_printed) - sb_printed)
        person = "child" if self.sb_cap and self.sb_cap <= 350 else "adult"
        return split_bill([(l.label, l.amount) for l in self.lines], self.franchise, used_before, sb_before, person)

    def matches(self) -> bool | None:
        """Does the printed split equal our calculation (to the centime)?"""
        calc = self.recompute()
        if calc is None:
            return None
        return all(abs(a.franchise - b.franchise) < 0.01 and abs(a.selbstbehalt - b.selbstbehalt) < 0.01
                   and abs(a.insurer - b.insurer) < 0.01 for a, b in zip(calc.lines, self.lines))


def parse_bill(text: str) -> Bill | None:
    """Find 'Leistung | Betrag | Franchise | Selbstbehalt | Vergütung' rows in extracted text."""
    rows = []
    for line in text.splitlines():
        m = re.match(r"^\s*([A-Za-zÄÖÜäöüéèàç][^\d\n]{2,60}?)\s*" + r"\s*".join([AMT] * 4) + r"\s*$", line.strip())
        if m and not re.match(r"(?i)total|summe|gesamt", m.group(1).strip()):
            rows.append(BillLine(m.group(1).strip(), *(_chf(m.group(i)) for i in range(2, 6))))
    if not rows:
        return None
    bill = Bill(rows)
    flat = re.sub(r"\s+", " ", text)
    m = re.search(r"Franchise\s*im\s*Kalenderjahr\s*\d{4}\s*:?\s*CHF\s*" + AMT + r"\s*von\s*CHF\s*" + AMT, flat, re.I)
    if m:
        bill.franchise_used_after, bill.franchise = _chf(m.group(1)), _chf(m.group(2))
    m = re.search(r"Selbstbehalt\s*im\s*Kalenderjahr\s*\d{4}\s*:?\s*CHF\s*" + AMT + r"\s*von\s*max\.?\s*CHF\s*" + AMT,
                  flat, re.I)
    if m:
        bill.sb_used_after, bill.sb_cap = _chf(m.group(1)), _chf(m.group(2))
    return bill


# --------------------------------------------------------------------------- entry point

def read_document(path: str | Path) -> Document:
    raw, method = extract_text(path)
    bill = parse_bill(raw)
    text, removed = redact(raw)
    return Document(Path(path).name, text[:MAX_CHARS_FOR_MODEL], method, removed, bill)
