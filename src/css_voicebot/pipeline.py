"""Question -> intent -> retrieval (+ calculation) -> Apertus -> answer with sources."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import lru_cache

from bag_scraper.retrieve import SYSTEM_PROMPT, BM25Index, Hit

from . import llm
from .calculator import ASSUMPTIONS, CostSplit, split_bill
from .config import settings
from .intents import Intent, classify

# Extra instruction per intent, appended to the shared system prompt.
INTENT_RULES = {
    "explain": "Erkläre verständlich, Schritt für Schritt, mit Quellenangaben.",
    "calculate": (
        "Die BERECHNUNG unten wurde vom System exakt gerechnet. Übernimm die Zahlen unverändert, "
        "erkläre den Rechenweg in einfachen Worten, nenne die Annahmen und die Quelle der Regel."
    ),
    "clarify": (
        "Es fehlen Angaben für einen individuellen Betrag. Nenne KEINEN Betrag für die Person. "
        "Kernregel (Art. 64 KVG): Solange die Franchise im Kalenderjahr nicht ausgeschöpft ist, bezahlt die "
        "Person die Kosten SELBST; erst darüber zahlt die Versicherung, abzüglich 10 % Selbstbehalt. "
        "Erkläre kurz das Prinzip und stelle EINE gezielte Rückfrage (Höhe der Franchise, Rechnungsbetrag, "
        "im laufenden Kalenderjahr bereits bezahlte Kosten). Biete alternativ ein allgemeines Beispiel an. "
        "Beende die Antwort mit genau dieser einen Frage an die Person."
    ),
    "guardrail_recommendation": (
        "Gib KEINE Empfehlung für eine bestimmte Franchise. Erkläre neutral die Faktoren "
        "(erwartete Gesundheitskosten, Prämienersparnis, finanzielle Reserve, Frist für den Wechsel) "
        "und nenne einen nächsten Schritt: Prämienrechner priminfo.admin.ch oder persönliche Beratung."
    ),
}

# Domain terms added to the search query per intent. Everyday words ("empfehlen", "Rechnung")
# otherwise pull unrelated pages (e.g. medicine FAQs) above the cost-sharing rules.
RETRIEVAL_HINTS = {
    "explain": "Franchise Selbstbehalt Kostenbeteiligung",
    "calculate": "Franchise Selbstbehalt Kostenbeteiligung 10 Prozent Höchstbetrag",
    "clarify": "Franchise Selbstbehalt Kostenbeteiligung Kalenderjahr",
    "guardrail_recommendation": "Wahlfranchise Franchise wählen wechseln Prämienrabatt Prämienrechner",
}

# Placed last in the user message: an 8B model follows the most recent instruction most reliably.
ANSWER_IN = {
    "de": "Antworte auf Hochdeutsch.",
    "fr": "Réponds en français, même si les consignes sont en allemand.",
    "it": "Rispondi in italiano, anche se le istruzioni sono in tedesco.",
}

FR_RETRIEVAL_HINT = "franchise quote-part participation aux coûts année civile"

REFER_PERSONAL_DATA = {
    "de": (
        "Ich habe keinen Zugriff auf Ihre persönlichen Abrechnungen und darf hier keine Versichertennummer "
        "oder Rechnungsdaten entgegennehmen. Bitte nennen Sie mir diese Angaben nicht. Ihre Abrechnungen "
        "sehen Sie sicher im Kundenportal myCSS, oder Sie wenden sich an das CSS-Kundencenter. "
        "Gerne erkläre ich Ihnen allgemein, wie Franchise und Selbstbehalt auf einer Abrechnung funktionieren."
    ),
    "fr": (
        "Je n'ai pas accès à vos décomptes personnels et je ne peux pas recevoir ici votre numéro d'assuré "
        "ni les données de votre facture. Merci de ne pas me les communiquer. Vous trouvez vos décomptes "
        "de manière sécurisée dans le portail client myCSS, ou contactez le service clientèle de la CSS. "
        "Je peux volontiers vous expliquer de manière générale comment fonctionnent franchise et quote-part."
    ),
}

FR_HINT = re.compile(r"\b(je|vous|est|les|une|quote-part|facture|combien|merci|bonjour)\b", re.I)
IT_HINT = re.compile(r"\b(sono|della|franchigia|quanto|grazie|buongiorno|fattura)\b", re.I)


def detect_lang(text: str) -> str:
    fr, it = len(FR_HINT.findall(text)), len(IT_HINT.findall(text))
    if fr >= 2 and fr >= it:
        return "fr"
    if it >= 2:
        return "it"
    return "de"


@dataclass
class Answer:
    question: str
    intent: str
    lang: str
    text: str
    sources: list[dict] = field(default_factory=list)  # {"n", "title", "url", "citation"}
    calculation: CostSplit | None = None
    used_llm: bool = False


@lru_cache(maxsize=1)
def index() -> BM25Index:
    path = settings.rag_dir / settings.rag_file
    if not path.exists():
        raise FileNotFoundError(
            f"No RAG corpus at {path}. The repo ships it in knowledge/ (check RAG_DIR in .env), or rebuild: "
            "cd scraper && uv run bag-scraper build-rag && uv run bag-scraper publish"
        )
    return BM25Index.load(settings.rag_dir, settings.rag_file)


def _sources(hits: list[Hit]) -> list[dict]:
    return [
        {"n": n, "title": h.chunk["title"], "url": h.chunk["url"], "citation": h.chunk["citation"]}
        for n, h in enumerate(hits, 1)
    ]


def build_messages(question: str, intent: Intent, hits: list[Hit], calc: CostSplit | None, lang: str) -> list[dict]:
    system = SYSTEM_PROMPT + "\n\nAUFGABE: " + INTENT_RULES.get(intent.name, INTENT_RULES["explain"])
    if lang != "de":  # the rules are German; without this the 8B model answers French questions in German
        system = f"{ANSWER_IN[lang]} (LANGUE / LINGUA: {lang.upper()})\n\n{system}"
    if lang != "de":
        system += f"\nAntworte in der Sprache der Frage ({lang})."
    sources = "\n\n".join(f"[Q{n}] {h.chunk['context']}\nURL: {h.chunk['url']}" for n, h in enumerate(hits, 1))
    user = f"QUELLEN:\n\n{sources}\n\n"
    if calc:
        user += "BERECHNUNG (vom System gerechnet):\n" + "\n".join(calc.steps())
        user += "\nAnnahmen:\n- " + "\n- ".join(ASSUMPTIONS) + "\n\n"
    user += f"FRAGE: {question}\n\n{ANSWER_IN[lang]}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _offline_text(intent: Intent, calc: CostSplit | None, sources: list[dict]) -> str:
    """Fallback when no LLM endpoint is configured: show what the model would have been given."""
    parts = [f"[Kein LLM konfiguriert – Intent: {intent.name}]"]
    if calc:
        parts += calc.steps()
    if intent.name == "clarify":
        parts.append("Rückfrage: Wie hoch ist Ihre Franchise, wie hoch ist die Rechnung, und wie viel "
                     "haben Sie dieses Jahr schon an Franchise bezahlt?")
    parts.append("Quellen:\n" + "\n".join(f"[Q{s['n']}] {s['citation']}" for s in sources))
    return "\n".join(parts)


def prepare(question: str, k: int | None = None) -> tuple[Answer, list[dict] | None]:
    """Everything up to the LLM call. Returns the answer so far and the messages (None = no LLM needed)."""
    intent = classify(question)
    lang = detect_lang(question)

    # Hand-over without retrieval or LLM: no personal data may enter the system.
    if intent.name == "refer_personal_data":
        return Answer(question, intent.name, lang, REFER_PERSONAL_DATA.get(lang, REFER_PERSONAL_DATA["de"])), None

    hint = RETRIEVAL_HINTS.get(intent.name, "") + (" " + FR_RETRIEVAL_HINT if lang == "fr" else "")
    hits = index().search(question + " " + hint, k=k or settings.top_k, per_source=1)
    calc = split_bill(intent.bill, intent.franchise) if intent.name == "calculate" else None
    sources = _sources(hits)

    if not settings.llm_configured:
        return Answer(question, intent.name, lang, _offline_text(intent, calc, sources), sources, calc), None
    a = Answer(question, intent.name, lang, "", sources, calc, used_llm=True)
    return a, build_messages(question, intent, hits, calc, lang)


def answer(question: str, k: int | None = None) -> Answer:
    a, messages = prepare(question, k)
    if messages:
        a.text = llm.chat(messages)
    return a


def answer_stream(question: str, k: int | None = None) -> Iterator[Answer]:
    """Yield the same Answer object with growing text, for the live demo."""
    a, messages = prepare(question, k)
    if not messages:
        yield a
        return
    for piece in llm.stream(messages):
        a.text += piece
        yield a
