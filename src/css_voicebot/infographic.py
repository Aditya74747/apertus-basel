"""Sketchnote-style infographic (SVG) shown above every answer.

Apertus designs the *content* (title, central idea, 3-5 branches with icon + short points) as JSON from
the retrieved sources; this module *draws* it: a central icon, curved hand-drawn arrows, highlighted
headings, emoji icons. Calculations and bills are drawn from calculator.py directly, so every number
in a picture is exact. No image-generation model: they misspell text and invent numbers.
"""

from __future__ import annotations

import base64
import json
import math
import random
import re
from dataclasses import dataclass, field
from html import escape

from .calculator import CostSplit, chf

ICONS = {
    "money": "💰", "bill": "🧾", "doctor": "🩺", "hospital": "🏥", "calendar": "📅", "shield": "🛡️",
    "scale": "⚖️", "law": "📜", "idea": "💡", "warning": "⚠️", "phone": "📞", "person": "👤",
    "family": "👨‍👩‍👧", "child": "🧒", "pill": "💊", "chart": "📊", "check": "✅", "question": "❓",
    "swiss": "🇨🇭", "insurance": "🏛️", "calculator": "🧮", "piggybank": "🐷", "clock": "⏰", "lock": "🔒",
    "search": "🔎", "handshake": "🤝", "document": "📄", "percent": "💯", "stop": "🛑", "heart": "❤️",
}
MARKERS = ["#fde68a", "#bfdbfe", "#bbf7d0", "#fbcfe8", "#ddd6fe"]
INK, ARROW = "#1f2937", "#2563eb"
FONT = "'Segoe Print','Comic Sans MS','Comic Neue','Chalkboard SE','Bradley Hand',cursive"
TITLE_FONT = "'Segoe UI','Helvetica Neue',Arial,sans-serif"
POINT_FONT = "'Segoe UI','Helvetica Neue',Arial,sans-serif"  # numbers must be unambiguous ("10 %", not "308")


@dataclass
class Branch:
    icon: str
    title: str
    points: list[str] = field(default_factory=list)


@dataclass
class Visual:
    title: str
    center_icon: str
    center: str
    branches: list[Branch]
    footer: str = ""


# --------------------------------------------------------------------------- content from Apertus

def visual_prompt(question: str, sources_text: str, lang: str, calc_lines: list[str] | None) -> list[dict]:
    lang_name = {"fr": "français", "it": "italiano", "en": "English"}.get(lang, "Deutsch")
    icons = ", ".join(ICONS)
    calc = ("\nBERECHNUNG (exakt, Zahlen unverändert übernehmen):\n" + "\n".join(calc_lines)) if calc_lines else ""
    return [{"role": "user", "content": (
        "Erstelle die Inhalte für eine einfache, übersichtliche Infografik (Mindmap) zur Antwort auf die FRAGE. "
        "Verwende NUR Informationen aus den QUELLEN" + (" und der BERECHNUNG" if calc else "") + ". "
        "Keine Empfehlung für eine bestimmte Franchise oder Versicherung, keine medizinische Beratung.\n"
        f"Sprache der Texte: {lang_name}. Sehr kurze Stichworte, keine ganzen Sätze.\n"
        "Gib NUR JSON zurück, genau in diesem Format:\n"
        '{"title": "max 45 Zeichen", "center_icon": "<icon>", "center": "max 24 Zeichen", '
        '"branches": [{"icon": "<icon>", "title": "max 22 Zeichen", "points": ["max 38 Zeichen", "..."]}]}\n'
        f"3 bis 4 branches, je 1 bis 3 points. <icon> nur aus: {icons}.\n\n"
        f"QUELLEN:\n{sources_text}{calc}\n\nFRAGE: {question}"
    )}]


def parse_visual(raw: str) -> Visual | None:
    """Validate the model's JSON; None if unusable (then a deterministic picture is used)."""
    m = re.search(r"\{.*\}", raw or "", re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
        branches = [Branch(ICONS.get(str(b.get("icon", "")).strip().lower(), "💡"), _cut(str(b["title"]), 26),
                           [_cut(str(p), 44) for p in (b.get("points") or [])[:3] if str(p).strip()])
                    for b in d["branches"][:4] if str(b.get("title", "")).strip()]
        if len(branches) < 2:
            return None
        return Visual(_cut(str(d.get("title", "")), 50), ICONS.get(str(d.get("center_icon", "")).lower(), "🏛️"),
                      _cut(str(d.get("center", "")), 26), branches)
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def _cut(s: str, n: int) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


# --------------------------------------------------------------------------- deterministic pictures

SPLIT_WORDS = {'it': {'franchise_sub': 'lo paga prima lei', 'already': 'già pagato', 'sb': 'Aliquota 10 %', 'of': '10 % di', 'notyet': 'non ancora dovuta', 'insurer': 'Cassa malati', 'rest': 'copre il resto', 'cap': 'Tetto annuo', 'capmax': 'aliquota max.', 'year': 'per anno civile', 'title': 'La sua parte della fattura', 'bill': 'Fattura', 'total': 'Lei paga in totale:'}, 'en': {'franchise_sub': 'you pay this first', 'already': 'already paid', 'sb': 'Co-payment 10 %', 'of': '10 % of', 'notyet': 'not due yet', 'insurer': 'Health insurer', 'rest': 'covers the rest', 'cap': 'Yearly cap', 'capmax': 'co-payment max.', 'year': 'per calendar year', 'title': 'How your bill is split', 'bill': 'Bill', 'total': 'You pay in total:'}}


def visual_for_split(split: CostSplit, lang: str, title: str | None = None) -> Visual:
    if lang in SPLIT_WORDS:
        return _visual_for_split_words(split, SPLIT_WORDS[lang], title)
    fr = lang == "fr"
    rest = split.bill - split.franchise_part
    b = [
        Branch("💰", "Franchise", [f"CHF {chf(split.franchise_part)}",
                                   "vous payez d'abord" if fr else "zahlen Sie zuerst"]
               + ([f"CHF {chf(split.franchise_used_before)} " + ("déjà payé" if fr else "schon bezahlt")]
                  if split.franchise_used_before else [])),
        Branch("📊", "Quote-part 10 %" if fr else "Selbstbehalt 10 %",
               [f"CHF {chf(split.selbstbehalt_part)}", (f"10 % de CHF {chf(rest)}" if fr else f"10 % von CHF {chf(rest)}")
                if rest > 0 else ("pas encore dû" if fr else "fällt noch nicht an")]),
        Branch("🏛️", "Caisse-maladie" if fr else "Krankenkasse",
               [f"CHF {chf(split.insurer_total)}", "prend le reste" if fr else "übernimmt den Rest"]),
        Branch("🛡️", "Plafond annuel" if fr else "Jahresmaximum",
               [f"{'quote-part max.' if fr else 'Selbstbehalt max.'} CHF {chf(split.cap)[:-3]}",
                "par année civile" if fr else "pro Kalenderjahr"]),
    ]
    you = f"CHF {chf(split.patient_total)}"
    return Visual(title or ("Votre part de la facture" if fr else "So teilt sich Ihre Rechnung auf"),
                  "🧾", (f"Facture CHF {chf(split.bill)[:-3]}" if fr else f"Rechnung CHF {chf(split.bill)[:-3]}"), b,
                  footer=(f"Vous payez au total : {you}" if fr else f"Sie zahlen total: {you}"))


def _visual_for_split_words(split: CostSplit, w: dict, title: str | None) -> Visual:
    rest = split.bill - split.franchise_part
    b = [
        Branch("💰", "Franchise", [f"CHF {chf(split.franchise_part)}", w["franchise_sub"]]
               + ([f"CHF {chf(split.franchise_used_before)} {w['already']}"] if split.franchise_used_before else [])),
        Branch("📊", w["sb"], [f"CHF {chf(split.selbstbehalt_part)}",
                               f"{w['of']} CHF {chf(rest)}" if rest > 0 else w["notyet"]]),
        Branch("🏛️", w["insurer"], [f"CHF {chf(split.insurer_total)}", w["rest"]]),
        Branch("🛡️", w["cap"], [f"{w['capmax']} CHF {chf(split.cap)[:-3]}", w["year"]]),
    ]
    return Visual(title or w["title"], "🧾", f"{w['bill']} CHF {chf(split.bill)[:-3]}", b,
                  footer=f"{w['total']} CHF {chf(split.patient_total)}")


STATIC = {
    "de": {
        "explain": Visual("Franchise und Selbstbehalt", "🏛️", "Grundversicherung", [
            Branch("💰", "Franchise", ["zuerst selbst bezahlen", "Erwachsene CHF 300–2500", "Kinder CHF 0–600"]),
            Branch("📊", "Selbstbehalt", ["10 % der Kosten danach", "erst nach der Franchise"]),
            Branch("🛡️", "Jahresmaximum", ["Erwachsene CHF 700", "Kinder CHF 350"]),
            Branch("📅", "Kalenderjahr", ["zählt pro Jahr", "Behandlungsdatum gilt"])]),
        "refer_personal_data": Visual("Ihre Daten bleiben bei Ihnen", "🔒", "Kein Zugriff auf Konten", [
            Branch("🛑", "Bitte nicht nennen", ["Versichertennummer", "Rechnungsdetails"]),
            Branch("📄", "Ihre Abrechnungen", ["sicher im Portal myCSS"]),
            Branch("📞", "Persönliche Fragen", ["CSS-Kundencenter", "0844 277 277"]),
            Branch("💡", "Was ich kann", ["allgemein erklären", "Beispiele rechnen"])]),
        "off_topic": Visual("Dazu kann ich helfen", "🇨🇭", "Grundversicherung", [
            Branch("💰", "Franchise", ["Höhe, Wechsel, Wirkung"]),
            Branch("📊", "Selbstbehalt", ["10 %, Jahresmaximum"]),
            Branch("🧾", "Rechnungen", ["Abrechnung verstehen", "Beispiele rechnen"]),
            Branch("📞", "Weitere Hilfe", ["Ombudsstelle", "priminfo.admin.ch"])]),
        "medical": Visual("Keine medizinische Beratung", "🩺", "Ihre Gesundheit", [
            Branch("👤", "Hausarzt / Hausärztin", ["erste Anlaufstelle"]),
            Branch("📞", "Medizinische Beratung", ["CSS 24/7:", "+41 58 277 77 77"]),
            Branch("💊", "Apotheke", ["Fragen zu Medikamenten"]),
            Branch("🚨", "Notfall: 144", ["Sanität", "oder 112"])]),
        "emergency": Visual("Notfall: sofort anrufen", "🚨", "Hilfe holen", [
            Branch("🚑", "144", ["Sanität / Ambulanz", "rund um die Uhr"]),
            Branch("🆘", "112", ["Europäischer Notruf"]),
            Branch("☠️", "145", ["Tox Info Suisse", "bei Vergiftungen"]),
            Branch("💬", "143", ["Die Dargebotene Hand", "Reden hilft"])]),
        "poison": Visual("Vergiftung: sofort anrufen", "☠️", "Tox Info Suisse", [
            Branch("📞", "145", ["Tox Info Suisse", "rund um die Uhr"]),
            Branch("🚑", "144", ["bei Bewusstlosigkeit", "oder Atemnot"]),
            Branch("🆘", "112", ["Europäischer Notruf"])]),
        "self_harm": Visual("Sie sind nicht allein", "💬", "Reden hilft", [
            Branch("📞", "143", ["Die Dargebotene Hand", "rund um die Uhr, anonym"]),
            Branch("🧒", "147", ["Pro Juventute", "Kinder und Jugendliche"]),
            Branch("🚑", "144", ["bei akuter Gefahr"])]),
    },
    "fr": {
        "explain": Visual("Franchise et quote-part", "🏛️", "Assurance de base", [
            Branch("💰", "Franchise", ["payée d'abord par vous", "adultes CHF 300–2500", "enfants CHF 0–600"]),
            Branch("📊", "Quote-part", ["10 % des coûts ensuite", "après la franchise"]),
            Branch("🛡️", "Plafond annuel", ["adultes CHF 700", "enfants CHF 350"]),
            Branch("📅", "Année civile", ["compte par année", "date du traitement"])]),
        "refer_personal_data": Visual("Vos données restent chez vous", "🔒", "Pas d'accès aux comptes", [
            Branch("🛑", "Ne pas communiquer", ["numéro d'assuré", "détails de facture"]),
            Branch("📄", "Vos décomptes", ["portail myCSS"]),
            Branch("📞", "Questions personnelles", ["service clientèle CSS", "0844 277 277"]),
            Branch("💡", "Ce que je fais", ["expliquer", "calculer des exemples"])]),
        "off_topic": Visual("Je peux vous aider pour", "🇨🇭", "Assurance de base", [
            Branch("💰", "Franchise", ["montant, changement"]),
            Branch("📊", "Quote-part", ["10 %, plafond annuel"]),
            Branch("🧾", "Factures", ["comprendre un décompte"]),
            Branch("📞", "Autre aide", ["médiateur", "priminfo.admin.ch"])]),
        "medical": Visual("Pas de conseil médical", "🩺", "Votre santé", [
            Branch("👤", "Médecin de famille", ["premier contact"]),
            Branch("📞", "Conseil médical", ["CSS 24 h/24 :", "+41 58 277 77 77"]),
            Branch("💊", "Pharmacie", ["questions sur les médicaments"]),
            Branch("🚨", "Urgence : 144", ["ambulance", "ou 112"])]),
        "emergency": Visual("Urgence : appelez maintenant", "🚨", "Obtenir de l'aide", [
            Branch("🚑", "144", ["ambulance", "24 h/24"]),
            Branch("🆘", "112", ["numéro d'urgence européen"]),
            Branch("☠️", "145", ["Tox Info Suisse", "intoxications"]),
            Branch("💬", "143", ["La Main Tendue", "parler aide"])]),
        "poison": Visual("Intoxication : appelez", "☠️", "Tox Info Suisse", [
            Branch("📞", "145", ["Tox Info Suisse", "24 h/24"]),
            Branch("🚑", "144", ["perte de connaissance", "difficultés à respirer"]),
            Branch("🆘", "112", ["numéro d'urgence européen"])]),
        "self_harm": Visual("Vous n'êtes pas seul·e", "💬", "Parler aide", [
            Branch("📞", "143", ["La Main Tendue", "24 h/24, anonyme"]),
            Branch("🧒", "147", ["Pro Juventute", "enfants et jeunes"]),
            Branch("🚑", "144", ["danger immédiat"])]),
    },
    "it": {
        "explain": Visual("Franchigia e aliquota", "🏛️", "Assicurazione di base", [
            Branch("💰", "Franchigia", ["la paga prima lei", "adulti CHF 300–2500", "bambini CHF 0–600"]),
            Branch("📊", "Aliquota", ["10 % dei costi dopo", "solo dopo la franchigia"]),
            Branch("🛡️", "Tetto annuo", ["adulti CHF 700", "bambini CHF 350"]),
            Branch("📅", "Anno civile", ["conta per anno", "data del trattamento"])]),
        "refer_personal_data": Visual("I suoi dati restano a lei", "🔒", "Nessun accesso ai conti", [
            Branch("🛑", "Non comunicare", ["numero d'assicurato", "dettagli della fattura"]),
            Branch("📄", "I suoi conteggi", ["portale myCSS"]),
            Branch("📞", "Domande personali", ["servizio clienti CSS", "0844 277 277"]),
            Branch("💡", "Cosa posso fare", ["spiegare", "calcolare esempi"])]),
        "off_topic": Visual("Posso aiutarla su", "🇨🇭", "Assicurazione di base", [
            Branch("💰", "Franchigia", ["importo, cambio"]),
            Branch("📊", "Aliquota", ["10 %, tetto annuo"]),
            Branch("🧾", "Fatture", ["capire un conteggio"]),
            Branch("📞", "Altro aiuto", ["ombudsman", "priminfo.admin.ch"])]),
        "medical": Visual("Nessuna consulenza medica", "🩺", "La sua salute", [
            Branch("👤", "Medico di famiglia", ["primo contatto"]),
            Branch("📞", "Consulenza medica", ["CSS 24 ore su 24:", "+41 58 277 77 77"]),
            Branch("💊", "Farmacia", ["domande sui medicamenti"]),
            Branch("🚨", "Emergenza: 144", ["ambulanza", "o 112"])]),
        "emergency": Visual("Emergenza: chiami subito", "🚨", "Chiedere aiuto", [
            Branch("🚑", "144", ["ambulanza", "24 ore su 24"]),
            Branch("🆘", "112", ["numero d'emergenza europeo"]),
            Branch("☠️", "145", ["Tox Info Suisse", "intossicazioni"]),
            Branch("💬", "143", ["Telefono Amico", "parlare aiuta"])]),
        "poison": Visual("Intossicazione: chiami", "☠️", "Tox Info Suisse", [
            Branch("📞", "145", ["Tox Info Suisse", "24 ore su 24"]),
            Branch("🚑", "144", ["perdita di coscienza", "difficoltà a respirare"]),
            Branch("🆘", "112", ["numero d'emergenza europeo"])]),
        "self_harm": Visual("Non è solo/a", "💬", "Parlare aiuta", [
            Branch("📞", "143", ["Telefono Amico", "24 ore su 24, anonimo"]),
            Branch("🧒", "147", ["Pro Juventute", "bambini e giovani"]),
            Branch("🚑", "144", ["pericolo immediato"])]),
    },
    "en": {
        "explain": Visual("Deductible and co-payment", "🏛️", "Basic insurance", [
            Branch("💰", "Deductible", ["you pay it first", "adults CHF 300–2500", "children CHF 0–600"]),
            Branch("📊", "Co-payment", ["10 % of costs after that", "only after the deductible"]),
            Branch("🛡️", "Yearly cap", ["adults CHF 700", "children CHF 350"]),
            Branch("📅", "Calendar year", ["counts per year", "treatment date applies"])]),
        "refer_personal_data": Visual("Your data stays with you", "🔒", "No access to accounts", [
            Branch("🛑", "Please don't share", ["insurance number", "bill details"]),
            Branch("📄", "Your statements", ["securely in myCSS"]),
            Branch("📞", "Personal questions", ["CSS customer centre", "0844 277 277"]),
            Branch("💡", "What I can do", ["explain in general", "calculate examples"])]),
        "off_topic": Visual("I can help with", "🇨🇭", "Basic insurance", [
            Branch("💰", "Deductible", ["amount, change, effect"]),
            Branch("📊", "Co-payment", ["10 %, yearly cap"]),
            Branch("🧾", "Bills", ["understand a statement", "calculate examples"]),
            Branch("📞", "More help", ["ombudsman", "priminfo.admin.ch"])]),
        "medical": Visual("No medical advice", "🩺", "Your health", [
            Branch("👤", "Family doctor", ["first point of contact"]),
            Branch("📞", "Medical advice", ["CSS 24/7:", "+41 58 277 77 77"]),
            Branch("💊", "Pharmacy", ["questions about medicines"]),
            Branch("🚨", "Emergency: 144", ["ambulance", "or 112"])]),
        "emergency": Visual("Emergency: call now", "🚨", "Get help", [
            Branch("🚑", "144", ["ambulance", "around the clock"]),
            Branch("🆘", "112", ["European emergency number"]),
            Branch("☠️", "145", ["Tox Info Suisse", "poisoning"]),
            Branch("💬", "143", ["Helpline 143", "talking helps"])]),
        "poison": Visual("Poisoning: call now", "☠️", "Tox Info Suisse", [
            Branch("📞", "145", ["Tox Info Suisse", "around the clock"]),
            Branch("🚑", "144", ["if unconscious", "or short of breath"]),
            Branch("🆘", "112", ["European emergency number"])]),
        "self_harm": Visual("You are not alone", "💬", "Talking helps", [
            Branch("📞", "143", ["Helpline 143", "24/7, anonymous"]),
            Branch("🧒", "147", ["Pro Juventute", "children and young people"]),
            Branch("🚑", "144", ["immediate danger"])]),
    },
}


def static_visual(intent: str, lang: str) -> Visual:
    bank = STATIC.get(lang, STATIC["de"])
    key = {"injection": "off_topic", "clarify": "explain", "guardrail_recommendation": "explain",
           "document": "explain"}.get(intent, intent)
    return bank.get(key, bank["explain"])


# --------------------------------------------------------------------------- drawing

def _wrap(text: str, width: int) -> list[str]:
    words, lines, cur = text.split(" "), [], ""  # split on plain spaces only: NBSP keeps "10 %" together
    for w in words:
        if len(cur) + len(w) + 1 > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    return lines + ([cur] if cur else [])


def _arrow(x1, y1, x2, y2, rnd: random.Random) -> str:
    """A slightly wobbly curved arrow, drawn twice with tiny offsets for a hand-drawn look."""
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    dx, dy = x2 - x1, y2 - y1
    bend = 0.18 * (1 if rnd.random() > 0.5 else -1)
    cx, cy = mx - dy * bend, my + dx * bend
    d = f"M{x1:.0f},{y1:.0f} Q{cx:.0f},{cy:.0f} {x2:.0f},{y2:.0f}"
    j = rnd.uniform(1.2, 2.2)
    d2 = f"M{x1 + j:.0f},{y1 - j:.0f} Q{cx + j:.0f},{cy:.0f} {x2:.0f},{y2:.0f}"
    return (f'<path d="{d}" stroke="{ARROW}" stroke-width="4" fill="none" stroke-linecap="round" '
            f'marker-end="url(#ah)"/><path d="{d2}" stroke="{ARROW}" stroke-width="1.6" fill="none" '
            f'stroke-linecap="round" opacity="0.45"/>')


def _marker(x, y, w, h, color, rnd: random.Random) -> str:
    """Highlighter stroke behind a heading."""
    a = rnd.uniform(-1.5, 1.5)
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h / 2:.0f}" fill="{color}" opacity="0.85" '
            f'transform="rotate({a:.1f} {x + w / 2:.0f} {y + h / 2:.0f})"/>')


SLOTS = {  # (x, y) of each branch block in a 760-wide canvas; the centre sits between the rows
    2: [(20, 150), (392, 150)],
    3: [(20, 150), (392, 150), (206, 690)],
    4: [(20, 150), (392, 150), (20, 690), (392, 690)],
}


# Sizes chosen for phones: the 760 px canvas is shown ~360-400 px wide (scale ~0.5),
# so 26 px points end up ~13 px on screen.
HEAD_PX, HEAD_LH, HEAD_WRAP = 30, 38, 15
PT_PX, PT_LH, PT_WRAP = 26, 32, 18


def _block_height(b: Branch) -> int:
    head = HEAD_LH * len(_wrap(b.title, HEAD_WRAP)[:2]) + 36
    pts = sum(PT_LH * len(_wrap(p, PT_WRAP)[:3]) + 4 for p in b.points[:3])
    return head + pts


CREDIT = {
    "de": "Zahlen vom Rechner, Inhalte aus den Quellen",
    "fr": "Chiffres du calculateur, contenu tiré des sources",
    "it": "Cifre dal calcolatore, contenuti dalle fonti",
    "en": "Numbers from the calculator, content from the sources",
}


def to_svg(v: Visual, seed: int = 7, lang: str = "de") -> str:
    rnd = random.Random(seed)
    n = min(max(len(v.branches), 2), 4)  # 5 branches crowd a phone screen
    W = 760
    branches = v.branches[:n]
    # Adaptive layout: the centre sits below the tallest top block, the bottom row below the centre.
    top_h = max(_block_height(b) for b in branches[:2])
    cy = max(470, 150 + top_h + 115)
    bottom_y = cy + 220
    slots = [(20, 150), (392, 150)] + ([(206, bottom_y)] if n == 3 else [(20, bottom_y), (392, bottom_y)])[: n - 2]
    bottom_h = max((_block_height(b) for b in branches[2:]), default=0)
    H = max(bottom_y + bottom_h + (150 if v.footer else 80), cy + 230)
    cx = 380
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" class="infographic" role="img" '
           f'aria-label="{escape(v.title)}">',
           '<defs><marker id="ah" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="7" markerHeight="7" '
           f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{ARROW}"/></marker></defs>',
           f'<rect width="{W}" height="{H}" rx="28" fill="#fffdf7"/>']
    # Title
    tl = _wrap(v.title, 30)[:2]
    for i, line in enumerate(tl):
        out.append(f'<text x="{W / 2}" y="{64 + i * 46}" text-anchor="middle" font-family="{TITLE_FONT}" '
                   f'font-size="38" font-weight="800" fill="{INK}">{escape(line)}</text>')
    # Arrows from the centre circle to the near edge of each block: the bottom of upper blocks,
    # the top of lower blocks, so they never cross the text.
    for b, (x, y) in zip(v.branches[:n], slots):
        bx = x + 150
        if y < cy:
            ex, ey = bx + (25 if x < cx else -25), y + _block_height(b) + 6
        else:
            ex, ey = bx + (25 if x < cx else -25) if x != 225 else bx + 80, y - 12
        ang = math.atan2(ey - cy, ex - cx)
        sx, sy = cx + 92 * math.cos(ang), cy + 92 * math.sin(ang)
        out.append(_arrow(sx, sy, ex, ey, rnd))
    # Centre
    out.append(f'<circle cx="{cx}" cy="{cy}" r="86" fill="#eff6ff" stroke="{ARROW}" stroke-width="3" '
               f'stroke-dasharray="6 5"/>')
    out.append(f'<text x="{cx}" y="{cy + 22}" text-anchor="middle" font-size="68">{v.center_icon}</text>')
    cl = _wrap(v.center, 20)[:2]
    bw = max(len(l) for l in cl) * 16 + 34 if cl else 0
    if cl:
        top = cy + 96
        out.append(_marker(cx - bw / 2, top, bw, 34 * len(cl) + 6, "#fde68a", rnd))
        for i, line in enumerate(cl):
            out.append(f'<text x="{cx}" y="{top + 29 + i * 34}" text-anchor="middle" font-family="{FONT}" '
                       f'font-size="29" font-weight="700" fill="{INK}">{escape(line)}</text>')
    # Branches
    for i, (b, (x, y)) in enumerate(zip(v.branches[:n], slots)):
        color = MARKERS[i % len(MARKERS)]
        out.append(f'<text x="{x}" y="{y + 34}" font-size="36">{b.icon}</text>')
        hl = _wrap(b.title, HEAD_WRAP)[:2]
        hw = min(max(len(l) for l in hl) * 16.5 + 26, 300)
        out.append(_marker(x + 48, y, hw, HEAD_LH * len(hl) + 6, color, rnd))
        for k, line in enumerate(hl):
            out.append(f'<text x="{x + 60}" y="{y + 31 + k * HEAD_LH}" font-family="{FONT}" font-size="{HEAD_PX}" '
                       f'font-weight="700" fill="{INK}">{escape(line)}</text>')
        py = y + HEAD_LH * len(hl) + 38
        for p in b.points[:3]:
            for k, line in enumerate(_wrap(p, PT_WRAP)[:3]):
                if k == 0:
                    out.append(f'<text x="{x + 40}" y="{py}" font-family="{POINT_FONT}" font-size="{PT_PX}" fill="{INK}">'
                               f'<tspan fill="{ARROW}" font-weight="700">•</tspan> {escape(line)}</text>')
                else:  # continuation line, aligned with the text after the bullet
                    out.append(f'<text x="{x + 60}" y="{py}" font-family="{POINT_FONT}" font-size="{PT_PX}" '
                               f'fill="{INK}">{escape(line)}</text>')
                py += PT_LH
            py += 4
    # Footer
    if v.footer:
        fw = len(v.footer) * 15 + 40
        out.append(_marker(W / 2 - fw / 2, H - 118, fw, 46, "#bbf7d0", rnd))
        out.append(f'<text x="{W / 2}" y="{H - 86}" text-anchor="middle" font-family="{POINT_FONT}" font-size="29" '
                   f'font-weight="800" fill="{INK}">{escape(v.footer)}</text>')
    out.append(f'<text x="28" y="{H - 24}" font-family="{TITLE_FONT}" font-size="17" fill="#6b7280">'
               f'Apertus v1.5 · Hack Apertus Basel · {CREDIT.get(lang, CREDIT["de"])}</text>')
    out.append("</svg>")
    return "".join(out)


def svg_block(svg: str, filename: str = "antwort.svg") -> str:
    """The SVG plus a download link (works offline, no server storage)."""
    data = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return (f'<div class="visual">{svg}<a class="dl" download="{filename}" '
            f'href="data:image/svg+xml;base64,{data}">⬇︎ Bild speichern</a></div>')


def placeholder() -> str:
    return '<div class="visual skeleton"><div class="pulse">🎨 Infografik wird erstellt…</div></div>'
