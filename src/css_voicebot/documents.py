"""Read PDFs and photos of documents, remove personal data, recognise and check bills.

Photos were removed once for data protection and re-enabled by Aditya (2026-12-04) with safeguards:
everything runs locally (pypdf for text PDFs, pypdfium2 + RapidOCR for scans and photos, open weights,
CPU), `redact()` strips names, insurance numbers, addresses and AHV numbers before any text reaches the
language model, and nothing is stored. The UI asks people to prefer the synthetic sample bills.
A photo of a real bill is personal health data: document this choice in the technical report.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from .calculator import CostSplit, split_bill

MAX_PDF_PAGES = 5
SAMPLE_PREFIX = "synthetic_leistungsabrechnung"  # the challenge's sample bills
MAX_CHARS_FOR_MODEL = 3500


@dataclass
class Document:
    name: str
    text: str                  # redacted text (safe to send to the model)
    method: str                # pdf-text | pdf-ocr | image-ocr
    removed: list[str] = field(default_factory=list)  # what kind of personal data was removed
    bill: "Bill | None" = None

    @property
    def is_sample(self) -> bool:
        return self.name.startswith(SAMPLE_PREFIX)

    @property
    def mentions_css(self) -> bool:
        """Does the document come from / mention CSS? (Used for the friendly note on other insurers' papers.)"""
        return bool(re.search(r"\bCSS\b|css\.ch|mycss", self.text, re.IGNORECASE))

    @property
    def is_empty(self) -> bool:
        return len(re.sub(r"\W", "", self.text)) < 20


# --------------------------------------------------------------------------- text extraction

@lru_cache(maxsize=1)
def _ocr_engine():
    try:
        from rapidocr_onnxruntime import RapidOCR
    except ImportError as e:
        raise RuntimeError("Image reading needs the 'ui' extra: uv sync --extra ui") from e
    return RapidOCR()


def _ocr_lines(image) -> str:
    """OCR an image (path or PIL image) and rebuild reading-order lines from the text boxes.

    RapidOCR returns one box per table cell; boxes whose vertical centres are close form one line,
    sorted left to right. That turns a bill table back into rows like 'Konsultation 180.00 180.00 0.00 0.00'.
    """
    import numpy as np

    if not isinstance(image, (str, Path)):
        image = np.array(image.convert("RGB"))
    import math

    result, _ = _ocr_engine()(image if not isinstance(image, Path) else str(image))
    result = result or []
    # Phone photos are tilted: estimate the skew from the boxes' top edges (median angle of wide boxes)
    # and straighten the coordinates, otherwise cells of one table row land on different lines.
    angles = sorted(math.atan2(p[1][1] - p[0][1], p[1][0] - p[0][0]) for p, _, _ in result
                    if p[1][0] - p[0][0] > 40)
    tilt = angles[len(angles) // 2] if angles else 0.0
    boxes = []
    for pts, text, _score in result:
        xs = [p[0] for p in pts]
        ys = [p[1] - p[0] * math.tan(tilt) for p in pts]  # y in the straightened frame
        boxes.append(((min(ys) + max(ys)) / 2, max(ys) - min(ys), min(xs), text))
    boxes.sort()
    lines: list[list] = []
    for y, h, x, text in boxes:
        if lines and abs(y - lines[-1][0]) < 0.6 * max(h, lines[-1][1]):
            lines[-1][2].append((x, text))
        else:
            lines.append([y, h, [(x, text)]])
    return "\n".join(" ".join(t for _, t in sorted(cells)) for _, _, cells in lines)




class DocumentRejected(ValueError):
    """The file cannot be processed (unsupported type, too long). The message is shown to the user."""


def extract_text(path: str | Path) -> tuple[str, str]:
    """(text, method). Type is detected from the content, not the file name.

    Text PDFs: embedded text. Scanned PDFs: pages rendered and OCR'd. Photos/images: OCR'd. All local.
    """
    path = Path(path)
    with open(path, "rb") as f:
        head = f.read(5)
    if head == b"%PDF-":
        import pypdf

        reader = pypdf.PdfReader(str(path))
        if len(reader.pages) > MAX_PDF_PAGES:
            raise DocumentRejected("too_long")
        text = "\n".join((p.extract_text() or "") for p in reader.pages)
        if len(re.sub(r"\W", "", text)) >= 50:
            return text, "pdf-text"
        import pypdfium2 as pdfium  # scanned PDF: render the pages and read them with OCR

        pdf = pdfium.PdfDocument(str(path))
        return "\n".join(_ocr_lines(pdf[i].render(scale=2).to_pil()) for i in range(len(pdf))), "pdf-ocr"
    try:
        from PIL import Image, ImageOps

        img = ImageOps.exif_transpose(Image.open(path))  # phone photos carry their rotation in EXIF
    except Exception as e:
        raise DocumentRejected("not_supported") from e
    img.thumbnail((2000, 2000))
    return _ocr_lines(img), "image-ocr"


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
