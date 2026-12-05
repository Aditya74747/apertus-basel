"""One summary picture for the whole conversation, shown when the user finishes.

Apertus condenses the conversation into 2-3 panels (JSON, like the per-answer pictures before); a
calculation from the conversation is added by code, so every CHF amount comes from calculator.py.
Without the model (offline, or an unusable reply) each question becomes a panel of its own.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .calculator import CostSplit, chf
from .infographic import TERMS, Branch, Visual, parse_visual


@dataclass
class Turn:
    question: str
    answer: str
    intent: str
    lang: str
    calc: CostSplit | None = None


@dataclass
class Transcript:
    turns: list[Turn] = field(default_factory=list)

    def add(self, question: str, answer: str, intent: str, lang: str, calc: CostSplit | None) -> None:
        if intent == "refer_personal_data" or not (answer or "").strip():
            return  # never keep turns that may contain personal data
        self.turns.append(Turn(question, answer, intent, lang, calc))
        del self.turns[:-12]


W = {
    "de": {"title": "Ihr Gespräch auf einen Blick", "n": "{n} Fragen geklärt", "one": "1 Frage geklärt",
           "bill": "Ihre Rechnung", "pay": "Sie zahlen", "ins": "Krankenkasse", "of": "von",
           "total": "Sie zahlen total: CHF {x}",
           "intent": {"explain": "Erklärt", "calculate": "Gerechnet", "clarify": "Nachgefragt",
                      "guardrail_recommendation": "Keine Empfehlung", "document": "Ihr Dokument"}},
    "fr": {"title": "Votre échange en bref", "n": "{n} questions traitées", "one": "1 question traitée",
           "bill": "Votre facture", "pay": "Vous payez", "ins": "Caisse-maladie", "of": "sur",
           "total": "Vous payez au total : CHF {x}",
           "intent": {"explain": "Expliqué", "calculate": "Calculé", "clarify": "Précisé",
                      "guardrail_recommendation": "Pas de conseil", "document": "Votre document"}},
    "it": {"title": "La conversazione in breve", "n": "{n} domande chiarite", "one": "1 domanda chiarita",
           "bill": "La sua fattura", "pay": "Lei paga", "ins": "Cassa malati", "of": "su",
           "total": "Lei paga in totale: CHF {x}",
           "intent": {"explain": "Spiegato", "calculate": "Calcolato", "clarify": "Chiarito",
                      "guardrail_recommendation": "Nessun consiglio", "document": "Il suo documento"}},
    "en": {"title": "Your conversation at a glance", "n": "{n} questions answered", "one": "1 question answered",
           "bill": "Your bill", "pay": "You pay", "ins": "Health insurer", "of": "of",
           "total": "You pay in total: CHF {x}",
           "intent": {"explain": "Explained", "calculate": "Worked out", "clarify": "Clarified",
                      "guardrail_recommendation": "No recommendation", "document": "Your document"}},
}
ICON = {"explain": "idea", "calculate": "calculator", "clarify": "question", "guardrail_recommendation": "scale",
        "document": "document", "off_topic": "talk", "medical": "doctor"}


def _calc_panel(c: CostSplit, w: dict) -> Branch:
    return Branch("bill", f"{w['bill']} CHF {chf(c.bill)[:-3]}",
                  [f"{w['pay']} CHF {chf(c.patient_total)}", f"{w['ins']} CHF {chf(c.insurer_total)}"])


# A calculation card is drawn from calculator.py; the model's own version (any title) is dropped.
CALC_TITLE = re.compile(r"calc|rechn|bill|beispiel|example|factur|fattur|esempio|exemple|beispiel|kosten\s*\w*\s*split|total", re.I)


def _split_points(points: list[str]) -> list[str]:
    """Long model points become several short ones at commas/semicolons, so nothing is ever cut."""
    out: list[str] = []
    for p in points:
        parts = [x.strip() for x in re.split(r"[;,]\s+(?![^()]*\))", p) if x.strip()] if len(p) > 44 else [p]
        out.extend(parts)
    return out[:6]


def _first_sentence(text: str, n: int = 60) -> str:
    t = re.sub(r"[*_#>`]|\[\d+\]", "", text or "").strip()
    t = re.split(r"(?<=[.!?])\s", t, maxsplit=1)[0]
    return t if len(t) <= n else t[: n - 1].rstrip() + "…"


def summary_prompt(turns: list[Turn], lang: str, panels: int, has_calc: bool = False) -> list[dict]:
    lang_name = {"fr": "français", "it": "italiano", "en": "English"}.get(lang, "Deutsch")
    convo = "\n\n".join(f"FRAGE: {t.question}\nANTWORT: {t.answer[:700]}" for t in turns[-6:])
    return [{"role": "user", "content": (
        "Fasse das folgende Gespräch über die Schweizer Grundversicherung als Tafel zusammen: "
        f"genau {panels} Felder, jedes ein Thema aus dem Gespräch, mit den wichtigsten Punkten. "
        "Nur was im Gespräch steht. Keine CHF-Beträge aus Berechnungen (die ergänzt das Programm). "
        + ("Kein Feld zur Berechnung oder Rechnung: dieses Feld ergänzt das Programm. " if has_calc else "") +
        "Keine Empfehlung für eine Franchise oder Versicherung, keine medizinische Beratung.\n"
        "FAKTEN (nie widersprechen): Franchise = fester Betrag pro Kalenderjahr, den man zuerst selbst zahlt "
        "(Erwachsene CHF 300–2500, Kinder CHF 0–600). "
        "Selbstbehalt = 10 % der Kosten über der Franchise, max. CHF 700 pro Jahr (Kinder CHF 350).\n"
        f"Sprache der Texte: {lang_name}. Sehr kurze Stichworte, keine Klammern, je Punkt nur eine Aussage.\n" + TERMS.get(lang, "") +
        "Gib NUR JSON zurück:\n"
        '{"title": "max 40 Zeichen", "center_icon": "<icon>", "center": "max 24 Zeichen", '
        '"branches": [{"icon": "<icon>", "title": "max 16 Zeichen", "points": ["max 40 Zeichen", "..."]}]}\n'
        "<icon> nur aus: money, bill, doctor, calendar, shield, scale, idea, phone, person, family, child, pill, "
        "chart, check, question, insurance, calculator, piggybank, clock, lock, document, percent, heart.\n\n"
        f"GESPRÄCH:\n{convo}"
    )}]


def summarize(transcript: Transcript, lang: str, chat=None) -> Visual | None:
    """The conversation as one board. `chat(messages) -> str` is the model call (None: offline)."""
    turns = transcript.turns
    if not turns:
        return None
    w = W.get(lang, W["de"])
    calc = next((t.calc for t in reversed(turns) if t.calc), None)
    n_q = len(turns)
    center = w["one"] if n_q == 1 else w["n"].format(n=n_q)
    room = 3 if calc else 4
    panels: list[Branch] = []
    if chat is not None:
        try:
            v = parse_visual(chat(summary_prompt(turns, lang, min(room, max(2, n_q)), calc is not None)), 160)
            if v:
                panels = [Branch(b.icon, b.title, _split_points(b.points)) for b in v.branches
                          if not (calc and CALC_TITLE.search(b.title))][:room]
        except Exception:
            panels = []
    if not panels:  # each question a panel: what it was, and the first sentence of the answer
        for t in [t for t in turns if not t.calc][-room:]:
            panels.append(Branch(ICON.get(t.intent, "idea"), w["intent"].get(t.intent, w["intent"]["explain"]),
                                 [_first_sentence(t.question, 48), _first_sentence(t.answer)]))
    if calc:
        panels.append(_calc_panel(calc, w))
    if len(panels) < 2 and calc is None and turns:
        t = turns[-1]
        panels.append(Branch("check", w["intent"].get(t.intent, w["intent"]["explain"]), [_first_sentence(t.answer)]))
    footer = w["total"].format(x=chf(calc.patient_total)) if calc else ""
    return Visual(w["title"], "talk", center, panels[:4], footer=footer)
