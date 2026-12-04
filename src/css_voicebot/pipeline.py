"""Question -> intent -> retrieval (+ calculation) -> Apertus -> answer with sources."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import lru_cache

from bag_scraper.retrieve import SYSTEM_PROMPT, BM25Index, Hit

from . import llm
from .calculator import ASSUMPTIONS, CostSplit, chf, split_bill
from .config import settings
from .intents import Intent, _fold, classify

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

# Placed last in the user message: models follow the most recent instruction most reliably.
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

# Function words per language (accent-folded). Swiss German forms are counted as German.
LANG_WORDS = {
    "de": set("""ich du sie wir und oder aber nicht ist sind habe hab hat bin die der das den dem ein eine einen
        mein meine meinen wie viel was muss kann wenn weil mit auf fur von zum zur noch schon auch bitte
        rechnung krankenkasse versicherung selbstbehalt bezahlen zahlen jetzt dieses jahr
        i isch han hani mini nid nod gsi cha chan mues muess zahle rachnig vo uf hett het""".split()),
    "fr": set("""je tu il elle nous vous et ou mais ne pas est sont ai le la les un une des du mon ma mes que qui
        quoi comment combien pourquoi pour avec dans sur facture assurance payer quote part merci bonjour
        deja encore cette ce dois faut annee""".split()),
    "it": set("""io sono che non della il lo gli per con mia mio quanto fattura franchigia grazie buongiorno
        devo pagare assicurazione anche ho questa anno""".split()),
}
LANG_NAMES = {"de": "Deutsch", "fr": "français", "it": "italiano"}
# Asked in the target language itself: the model follows that more reliably.
SUMMARY_IN = {
    "de": "Die Frage war teilweise auf Deutsch: Fasse am Schluss das Wichtigste in 1-2 Sätzen auf Deutsch zusammen.",
    "fr": "La question était en partie en français : termine par un résumé de 1 ou 2 phrases en français.",
    "it": "La domanda era in parte in italiano: concludi con un riassunto di 1-2 frasi in italiano.",
}


def detect_langs(text: str) -> tuple[str, str | None]:
    """(main language, second language or None) of a possibly mixed question.

    Mixed speech ("Ich habe eine Rechnung, mais je ne comprends pas la quote-part") is common in
    Switzerland. The language with the most function words wins; ties go to the language used first.
    A second language counts when it has at least 2 words and 30 % of the main language's count.
    """
    words = re.findall(r"[a-z]+", _fold(text))
    counts = {lang: sum(w in vocab for w in words) for lang, vocab in LANG_WORDS.items()}
    first = {lang: next((i for i, w in enumerate(words) if w in vocab), len(words))
             for lang, vocab in LANG_WORDS.items()}
    ranked = sorted(counts, key=lambda l: (-counts[l], first[l]))
    main, second = ranked[0], ranked[1]
    if counts[main] == 0:
        return "de", None
    if counts[second] >= 2 and counts[second] >= 0.3 * counts[main]:
        return main, second
    return main, None


def detect_lang(text: str) -> str:
    return detect_langs(text)[0]


@dataclass
class Answer:
    question: str
    intent: str
    lang: str
    text: str
    lang2: str | None = None  # second language of a mixed question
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


def build_messages(question: str, intent: Intent, hits: list[Hit], calc: CostSplit | None, lang: str,
                   lang2: str | None = None, history: list[dict] | None = None, ask: str | None = None,
                   notes: list[str] | None = None) -> list[dict]:
    system = SYSTEM_PROMPT + "\n\nAUFGABE: " + INTENT_RULES.get(intent.name, INTENT_RULES["explain"])
    if ask:  # multi-turn: the conversation decided which single value is still missing
        known = [f"{label} CHF {chf(v)}" for label, v in (("Rechnung", intent.bill), ("Franchise", intent.franchise))
                 if v is not None]
        system += ("\nBereits bekannt aus dem Gespräch: " + ", ".join(known) + "." if known else "")
        system += f"\nStelle GENAU diese eine Rückfrage, wörtlich am Schluss: «{ask}»"
    if history:
        system += ("\nDer bisherige Gesprächsverlauf steht vor der aktuellen Frage. Zahlen NUR aus der BERECHNUNG "
                   "unten verwenden, nicht aus früheren Antworten.")
    system += "\nHalte dich kurz (höchstens etwa 120 Wörter): die Antwort wird auf dem Handy gelesen."
    if lang != "de":  # the rules are German; without this the model may answer French questions in German
        system = f"{ANSWER_IN[lang]} (LANGUE / LINGUA: {lang.upper()})\n\n{system}"
    sources = "\n\n".join(f"[Q{n}] {h.chunk['context']}\nURL: {h.chunk['url']}" for n, h in enumerate(hits, 1))
    user = f"QUELLEN:\n\n{sources}\n\n"
    if calc:
        user += "BERECHNUNG (vom System gerechnet):\n" + "\n".join(calc.steps())
        user += "\nAnnahmen:\n- " + "\n- ".join(ASSUMPTIONS + (notes or [])) + "\n\n"
    user += f"FRAGE: {question}\n\n{ANSWER_IN[lang]}"
    if lang2:
        user += f" {SUMMARY_IN[lang2]}"
    return [{"role": "system", "content": system}, *(history or []), {"role": "user", "content": user}]


def _offline_text(intent: Intent, calc: CostSplit | None, sources: list[dict], ask: str | None = None,
                  notes: list[str] | None = None) -> str:
    """Fallback when no LLM endpoint is configured: show what the model would have been given."""
    parts = [f"[Kein LLM konfiguriert – Intent: {intent.name}]"]
    if calc:
        parts += calc.steps() + list(notes or [])
    if ask:
        parts.append(f"Rückfrage: {ask}")
    elif intent.name == "clarify":
        parts.append("Rückfrage: Wie hoch ist Ihre Franchise, wie hoch ist die Rechnung, und wie viel "
                     "haben Sie dieses Jahr schon an Franchise bezahlt?")
    parts.append("Quellen:\n" + "\n".join(f"[Q{s['n']}] {s['citation']}" for s in sources))
    return "\n".join(parts)


def prepare(question: str, k: int | None = None, turn=None, history: list[dict] | None = None,
            lang: str | None = None) -> tuple[Answer, list[dict] | None]:
    """Everything up to the LLM call. Returns the answer so far and the messages (None = no LLM needed).

    Single questions: `turn` is None and the question is classified on its own.
    Chat (conversation.py): `turn` carries the intent, calculation and follow-up question decided with the
    conversation state, `history` the recent messages, `lang` the conversation's language.
    """
    intent = turn.intent if turn else classify(question)
    detected, lang2 = detect_langs(question)
    lang = lang or detected
    lang2 = None if lang2 == lang else lang2

    # Hand-over without retrieval or LLM: no personal data may enter the system.
    if intent.name == "refer_personal_data":
        texts = [REFER_PERSONAL_DATA.get(l, REFER_PERSONAL_DATA["de"]) for l in dict.fromkeys([lang, lang2]) if l]
        return Answer(question, intent.name, lang, "\n\n".join(texts), lang2=lang2), None

    search = turn.search if turn and turn.search else question
    hint = RETRIEVAL_HINTS.get(intent.name, "") + (" " + FR_RETRIEVAL_HINT if "fr" in (lang, lang2) else "")
    hits = index().search(search + " " + hint, k=k or settings.top_k, per_source=1)
    if turn:
        calc = turn.calc
    else:
        calc = split_bill(intent.bill, intent.franchise) if intent.name == "calculate" else None
    ask, notes = (turn.ask, turn.notes) if turn else (None, None)
    sources = _sources(hits)

    if not settings.llm_configured:
        text = _offline_text(intent, calc, sources, ask, notes)
        return Answer(question, intent.name, lang, text, lang2, sources, calc), None
    a = Answer(question, intent.name, lang, "", lang2, sources, calc, used_llm=True)
    return a, build_messages(question, intent, hits, calc, lang, lang2, history, ask, notes)


def answer(question: str, k: int | None = None, **chat) -> Answer:
    a, messages = prepare(question, k, **chat)
    if messages:
        a.text = llm.chat(messages)
    return a


def answer_stream(question: str, k: int | None = None, **chat) -> Iterator[Answer]:
    """Yield the same Answer object with growing text, for the live demo. `chat`: see prepare()."""
    a, messages = prepare(question, k, **chat)
    if not messages:
        yield a
        return
    for piece in llm.stream(messages):
        a.text += piece
        yield a
