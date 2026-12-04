"""Deterministic cost-sharing calculator: Franchise first, then Selbstbehalt, capped per year.

Arithmetic stays out of the LLM. The model only explains the steps computed here.

Rules of the simplified basic model (KVG Art. 64, KVV Art. 103, Stand 2026):
- The insured person pays the bill until the yearly Franchise is used up.
- Above the Franchise, they pay a Selbstbehalt of 10 % of the remaining costs.
- The Selbstbehalt is capped per calendar year: CHF 700 for adults, CHF 350 for children.
Not modelled: hospital contribution (Spitalbeitrag), 20 % Selbstbehalt on some medicines,
maternity exemptions, non-covered services. Answers must say so.
"""

from __future__ import annotations

from dataclasses import dataclass, field

SELBSTBEHALT_RATE = 0.10
SELBSTBEHALT_CAP = {"adult": 700.0, "child": 350.0}
ADULT_FRANCHISES = (300, 500, 1000, 1500, 2000, 2500)
CHILD_FRANCHISES = (0, 100, 200, 300, 400, 500, 600)

ASSUMPTIONS = [
    "Vereinfachtes Grundmodell der obligatorischen Grundversicherung (KVG), Stand 2026.",
    "Alle Leistungen sind von der Grundversicherung anerkannt.",
    "Ohne Spitalbeitrag, ohne erhöhten Selbstbehalt bei Medikamenten, ohne Mutterschaftsleistungen.",
    "Franchise und Selbstbehalt gelten pro Kalenderjahr (massgebend ist das Behandlungsdatum).",
]


@dataclass
class Line:
    label: str
    amount: float
    franchise: float = 0.0
    selbstbehalt: float = 0.0
    insurer: float = 0.0


@dataclass
class CostSplit:
    bill: float
    franchise: float
    franchise_used_before: float
    selbstbehalt_paid_before: float
    lines: list[Line] = field(default_factory=list)
    cap: float = 700.0

    @property
    def franchise_part(self) -> float:
        return round(sum(l.franchise for l in self.lines), 2)

    @property
    def selbstbehalt_part(self) -> float:
        return round(sum(l.selbstbehalt for l in self.lines), 2)

    @property
    def patient_total(self) -> float:
        return round(self.franchise_part + self.selbstbehalt_part, 2)

    @property
    def insurer_total(self) -> float:
        return round(sum(l.insurer for l in self.lines), 2)

    def steps(self) -> list[str]:
        """Step-by-step explanation in German, for the prompt and the UI."""
        open_f = max(0.0, self.franchise - self.franchise_used_before)
        rest = self.bill - self.franchise_part
        s = [
            f"Rechnung: CHF {chf(self.bill)}. Franchise: CHF {chf(self.franchise)}, "
            f"davon dieses Jahr schon bezahlt: CHF {chf(self.franchise_used_before)} "
            f"(noch offen: CHF {chf(open_f)}).",
            f"1. Franchise: Sie zahlen zuerst CHF {chf(self.franchise_part)}.",
        ]
        if rest > 0:
            nominal = round(rest * SELBSTBEHALT_RATE, 2)
            if self._capped() and nominal > self.selbstbehalt_part + 0.005:
                # Say both numbers: 10 % would be more, but only what is left below the yearly cap is due.
                s.append(
                    f"2. Selbstbehalt: 10 % der restlichen CHF {chf(rest)} wären CHF {chf(nominal)}. "
                    f"Wegen des Jahresmaximums von CHF {chf(self.cap)} (davon dieses Jahr schon bezahlt: "
                    f"CHF {chf(self.selbstbehalt_paid_before)}) zahlen Sie nur noch CHF {chf(self.selbstbehalt_part)}."
                )
            else:
                s.append(f"2. Selbstbehalt: 10 % der restlichen CHF {chf(rest)} = CHF {chf(self.selbstbehalt_part)}"
                         + (f" (Jahresmaximum CHF {chf(self.cap)} erreicht)" if self._capped() else "") + ".")
            s.append(f"3. Die Versicherung zahlt den Rest: CHF {chf(self.insurer_total)}.")
        else:
            s.append("2. Die ganze Rechnung liegt innerhalb der Franchise, es fällt noch kein Selbstbehalt an.")
        s.append(
            f"Total für Sie: CHF {chf(self.patient_total)}, für die Versicherung: CHF {chf(self.insurer_total)}."
        )
        return s

    def _capped(self) -> bool:
        return self.selbstbehalt_paid_before + self.selbstbehalt_part >= self.cap - 0.005


def split_bill(
    lines: list[tuple[str, float]] | float,
    franchise: float,
    franchise_used_before: float = 0.0,
    selbstbehalt_paid_before: float = 0.0,
    person: str = "adult",
) -> CostSplit:
    """Split one bill (a total or a list of (label, amount) lines) between patient and insurer."""
    if isinstance(lines, (int, float)):
        lines = [("Rechnung", float(lines))]
    cap = SELBSTBEHALT_CAP[person]
    f_open = max(0.0, franchise - franchise_used_before)
    sb_open = max(0.0, cap - selbstbehalt_paid_before)
    out = []
    for label, amount in lines:
        f = min(amount, f_open)
        f_open -= f
        sb = min(round((amount - f) * SELBSTBEHALT_RATE, 2), sb_open)
        sb_open -= sb
        out.append(Line(label, amount, round(f, 2), round(sb, 2), round(amount - f - sb, 2)))
    return CostSplit(
        bill=round(sum(a for _, a in lines), 2),
        franchise=franchise,
        franchise_used_before=franchise_used_before,
        selbstbehalt_paid_before=selbstbehalt_paid_before,
        lines=out,
        cap=cap,
    )


def chf(x: float) -> str:
    """1200.0 -> 1'200.00 (Swiss format)."""
    return f"{x:,.2f}".replace(",", "'")
