"""HTML for the graphical answer: intent badge, answer text, cost-split bar, steps, bill view, sources.

All numbers in the graphics come from calculator.py (the same values the text answer is given),
never from the language model. Styling lives in CSS (see app.CSS); this module only builds markup.
"""

from __future__ import annotations

import html
import re

from .calculator import CostSplit, chf

L = {
    "de": dict(you="Sie zahlen", franchise="Franchise", sb="Selbstbehalt 10 %", insurer="Krankenkasse",
               steps="So wird gerechnet", cap="Selbstbehalt im Jahr", of="von max.", sources="Quellen",
               bill="Ihre Abrechnung", service="Leistung", amount="Betrag", check_ok="Nachgerechnet: stimmt",
               check_bad="Nachgerechnet: weicht ab, bitte bei der Krankenkasse nachfragen",
               check_none="Jahresfranchise nicht erkannt: Aufteilung wie gedruckt", total="Total",
               removed="Aus Datenschutzgründen entfernt", doc="Dokument", read="gelesen mit",
               note="Allgemeine Information, keine persönliche Beratung.", thinking="Antwort wird geschrieben…",
               assumptions="Annahmen", first_bill="Rechnung", already="schon bezahlt"),
    "fr": dict(you="Vous payez", franchise="Franchise", sb="Quote-part 10 %", insurer="Caisse-maladie",
               steps="Le calcul", cap="Quote-part de l'année", of="sur max.", sources="Sources",
               bill="Votre décompte", service="Prestation", amount="Montant", check_ok="Vérifié : correct",
               check_bad="Vérifié : écart, demandez à votre caisse-maladie",
               check_none="Franchise annuelle non reconnue : répartition telle qu'imprimée", total="Total",
               removed="Retiré pour la protection des données", doc="Document", read="lu par",
               note="Information générale, pas de conseil personnel.", thinking="Réponse en cours…",
               assumptions="Hypothèses", first_bill="Facture", already="déjà payé"),
}
INTENT_BADGE = {
    "explain": ("📘", "Erklärung", "Explication", "blue"),
    "calculate": ("🧮", "Berechnung", "Calcul", "green"),
    "clarify": ("❓", "Rückfrage", "Question", "amber"),
    "guardrail_recommendation": ("⚖️", "Neutrale Information", "Information neutre", "violet"),
    "refer_personal_data": ("🔒", "Datenschutz", "Protection des données", "slate"),
    "document": ("📄", "Dokument erklärt", "Document expliqué", "blue"),
    "off_topic": ("🚫", "Nicht mein Thema", "Hors sujet", "slate"),
    "scope_unavailable": ("⚠️", "Prüfung nicht verfügbar", "Vérification indisponible", "amber"),
    "scope_invalid": ("⚠️", "Prüfung nicht verfügbar", "Vérification indisponible", "amber"),
    "injection": ("🛡️", "Regeln bleiben", "Règles maintenues", "slate"),
    "medical": ("🩺", "Keine medizinische Beratung", "Pas de conseil médical", "red"),
    "emergency": ("🚨", "Notfall: 144", "Urgence : 144", "red"),
    "poison": ("☠️", "Vergiftung: 145", "Intoxication : 145", "red"),
    "self_harm": ("💬", "Hilfe: 143", "Aide : 143", "red"),
}
METHOD = {"pdf-text": "PDF-Text", "pdf-ocr": "Texterkennung (OCR, lokal)", "image-ocr": "Texterkennung (OCR, lokal)"}


def _l(lang: str) -> dict:
    return L.get(lang, L["de"])


def md(text: str) -> str:
    """Tiny Markdown subset -> HTML: **bold**, lists, paragraphs, [Q1] citation chips. Escapes everything else."""
    t = html.escape(text)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    # Citations as [Q1], [Q1, Q2] or (Q1, Q3): the model uses both bracket styles.
    t = re.sub(r"[\[(]((?:Q\d+(?:,\s*)?)+)[\])]", lambda m: "".join(
        f'<a class="cite" href="#src-{n}">{n}</a>' for n in re.findall(r"Q(\d+)", m.group(1))), t)
    t = re.sub(r"(</a>)\s*(?=<a class=\"cite\")", r"\1", t)
    out, items = [], []
    for line in t.splitlines():
        s = line.strip()
        m = re.match(r"^(?:[-*•]|\d+[.)])\s+(.*)", s)
        if m:
            items.append(f"<li>{m.group(1)}</li>")
            continue
        if items:
            out.append("<ul>" + "".join(items) + "</ul>")
            items = []
        if s:
            out.append(f"<p>{s}</p>")
    if items:
        out.append("<ul>" + "".join(items) + "</ul>")
    return "".join(out)


def badge(intent: str, lang: str, lang2: str | None = None) -> str:
    icon, de, fr, color = INTENT_BADGE.get(intent, INTENT_BADGE["explain"])
    langs = (lang + ("+" + lang2 if lang2 else "")).upper()
    return (f'<div class="badges"><span class="badge {color}">{icon} {fr if lang == "fr" else de}</span>'
            f'<span class="badge lang">{langs}</span></div>')


def cost_bar(split: CostSplit, lang: str = "de") -> str:
    """Stacked bar: Franchise | Selbstbehalt | Krankenkasse, with amounts and a legend."""
    t = _l(lang)
    total = split.bill or 1
    segs = [("franchise", split.franchise_part, t["franchise"]), ("sb", split.selbstbehalt_part, t["sb"]),
            ("insurer", split.insurer_total, t["insurer"])]
    bar = "".join(
        f'<div class="seg {k}" style="width:{max(v / total * 100, 0):.2f}%" title="{lbl}: CHF {chf(v)}">'
        f'{"CHF " + chf(v)[:-3] if v / total > 0.14 else ""}</div>' for k, v, lbl in segs if v > 0)
    legend = "".join(f'<span><i class="dot {k}"></i>{lbl}: <b>CHF {chf(v)}</b></span>' for k, v, lbl in segs)
    return (f'<div class="split"><div class="split-head"><span>{t["you"]}</span>'
            f'<span class="big">CHF {chf(split.patient_total)}</span>'
            f'<span class="muted">/ {t["first_bill"]} CHF {chf(split.bill)}</span></div>'
            f'<div class="bar">{bar}</div><div class="legend">{legend}</div></div>')


def cap_meter(split: CostSplit, lang: str = "de") -> str:
    t = _l(lang)
    used = split.selbstbehalt_paid_before + split.selbstbehalt_part
    pct = min(used / split.cap * 100, 100) if split.cap else 0
    return (f'<div class="meter"><div class="meter-head">{t["cap"]}: <b>CHF {chf(used)}</b> {t["of"]} '
            f'CHF {chf(split.cap)}</div><div class="track"><div class="fill" style="width:{pct:.1f}%"></div>'
            f'</div></div>')


def steps(split: CostSplit, lang: str = "de") -> str:
    t = _l(lang)
    rest = split.bill - split.franchise_part
    if lang == "fr":
        items = [f"Franchise d'abord : vous payez <b>CHF {chf(split.franchise_part)}</b>"
                 + (f" (CHF {chf(split.franchise_used_before)} {t['already']})" if split.franchise_used_before else ""),
                 f"Reste CHF {chf(rest)} : quote-part de 10 % = <b>CHF {chf(split.selbstbehalt_part)}</b>",
                 f"La caisse-maladie paie le reste : <b>CHF {chf(split.insurer_total)}</b>"]
    else:
        items = [f"Zuerst die Franchise: Sie zahlen <b>CHF {chf(split.franchise_part)}</b>"
                 + (f" (CHF {chf(split.franchise_used_before)} {t['already']})" if split.franchise_used_before else ""),
                 f"Rest CHF {chf(rest)}: davon 10 % Selbstbehalt = <b>CHF {chf(split.selbstbehalt_part)}</b>",
                 f"Die Krankenkasse zahlt den Rest: <b>CHF {chf(split.insurer_total)}</b>"]
    if rest <= 0:
        items = items[:1] + [items[2]]
    return (f'<div class="steps"><div class="steps-title">{t["steps"]}</div>'
            + "".join(f'<div class="step"><span class="num">{i}</span><span>{s}</span></div>'
                      for i, s in enumerate(items, 1)) + "</div>")


def bill_view(bill, lang: str = "de") -> str:
    """The recognised bill, one row per service, each with its own mini split bar, plus the check result."""
    t = _l(lang)
    rows = []
    for ln in bill.lines:
        tot = ln.amount or 1
        mini = "".join(f'<div class="seg {k}" style="width:{v / tot * 100:.1f}%"></div>'
                       for k, v in (("franchise", ln.franchise), ("sb", ln.selbstbehalt), ("insurer", ln.insurer)) if v)
        rows.append(f"<tr><td>{html.escape(ln.label)}</td><td class='r'>{chf(ln.amount)}</td>"
                    f"<td class='r'>{chf(ln.franchise)}</td><td class='r'>{chf(ln.selbstbehalt)}</td>"
                    f"<td class='r'>{chf(ln.insurer)}</td><td class='minibar'><div class='bar thin'>{mini}</div></td></tr>")
    f, sb, ins = bill.printed()
    rows.append(f"<tr class='tot'><td>{t['total']}</td><td class='r'>{chf(bill.total)}</td><td class='r'>{chf(f)}</td>"
                f"<td class='r'>{chf(sb)}</td><td class='r'>{chf(ins)}</td><td></td></tr>")
    ok = bill.matches()
    check = (f'<div class="check ok">✓ {t["check_ok"]}</div>' if ok else
             f'<div class="check none">ℹ️ {t["check_none"]}</div>' if ok is None else
             f'<div class="check bad">⚠️ {t["check_bad"]}</div>')
    head = (f"<tr><th>{t['service']}</th><th class='r'>{t['amount']}</th><th class='r'>{t['franchise']}</th>"
            f"<th class='r'>{t['sb'].split(' ')[0]}</th><th class='r'>{t['insurer']}</th><th></th></tr>")
    return (f'<div class="billview"><div class="steps-title">📄 {t["bill"]}</div>'
            f'<div class="tablewrap"><table>{head}{"".join(rows)}</table></div>{check}</div>')


def _source_kind(s: dict, lang: str) -> tuple[str, str]:
    url, cit = s["url"], s.get("citation", "")
    de = lang != "fr"
    if "Quellen:" in cit or "Sources:" in cit:
        return "curated", "Erklärung" if de else "Explication"
    if "fedlex" in url:
        return "law", "Gesetz" if de else "Loi"
    if url.startswith("challenge://"):
        return "example", "Beispiel" if de else "Exemple"
    if "css.ch" in url:
        return "insurer", "CSS"
    if "om-kv" in url:
        return "ombud", "Ombudsstelle" if de else "Médiateur"
    return "federal", "Bund" if de else "Confédération"


def sources(srcs: list[dict], lang: str = "de") -> str:
    if not srcs:
        return ""
    cards = []
    for s in srcs:
        kind, label = _source_kind(s, lang)
        date = re.search(r"Stand (\d{4}-\d{2}-\d{2})", s.get("citation", ""))
        href = s["url"] if s["url"].startswith("http") else "#"
        cards.append(f'<a class="src" id="src-{s["n"]}" href="{html.escape(href)}" target="_blank" rel="noopener">'
                     f'<span class="srcn">{s["n"]}</span><span class="kind {kind}">{label}</span>'
                     f'<span class="srct">{html.escape(s["title"])}</span>'
                     f'{f"<span class=muted>{date.group(1)}</span>" if date else ""}</a>')
    return f'<div class="sources"><div class="steps-title">📚 {_l(lang)["sources"]}</div>{"".join(cards)}</div>'


def doc_note(a, lang: str = "de") -> str:
    t = _l(lang)
    if not getattr(a, "doc_name", None):
        return ""
    removed = f' · 🔒 {t["removed"]}: {", ".join(a.doc_removed)}' if a.doc_removed else ""
    return (f'<div class="docnote">📎 {t["doc"]}: <b>{html.escape(a.doc_name)}</b> · {t["read"]} '
            f'{METHOD.get(a.doc_method, a.doc_method)}{removed}</div>')


def answer_card(a, streaming: bool = False) -> str:
    """The whole graphical answer for one turn."""
    lang = a.lang if a.lang in L else "de"
    t = _l(lang)
    text = md(a.text) if a.text else f'<p class="muted pulse">{t["thinking"]}</p>'
    parts = [badge(a.intent, lang, a.lang2), doc_note(a, lang), f'<div class="answer">{text}</div>']
    if getattr(a, "bill", None):
        parts.append(bill_view(a.bill, lang))
    if a.calculation:
        parts += [cost_bar(a.calculation, lang), steps(a.calculation, lang), cap_meter(a.calculation, lang)]
    if not streaming:
        parts.append(sources(a.sources, lang))
    if getattr(a, "outro", None):
        parts.append(f'<div class="outro">{md(a.outro)}</div>')
    parts.append(f'<div class="foot">{t["note"]}</div>')
    return '<div class="card">' + "".join(p for p in parts if p) + "</div>"
