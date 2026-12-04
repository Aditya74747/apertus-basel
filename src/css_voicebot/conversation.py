"""Conversation memory for one browser session: chat history + the numbers needed for a calculation.

Test cases 4 and 8 expect "clarify -> answer": the bot asks for the franchise, the user replies
"300 Franken", and the bot must still know the bill amount from the turn before. This module keeps
that state (slots) across turns and decides, per turn, which intent the pipeline should answer.

Privacy (challenge rule: no personal data entered *or stored*):
- State lives only in memory, in the user's session (Gradio `gr.State`); nothing is written to disk.
- Turns routed to the personal-data hand-over are never added to the history or the slots.
- Only synthetic amounts are kept (franchise, bill, already paid, adult/child), never names or numbers
  that identify a person.

Arithmetic still happens in calculator.py. The LLM only sees the computed steps.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field

from .calculator import CostSplit, split_bill
from .intents import AMOUNT, FRANCHISE_WORD, Intent, _fold, _near, _num, classify
from .numbers import words_to_digits

MAX_HISTORY_TURNS = 6  # user + assistant messages sent to the model as context (3 exchanges)

# "my franchise is already used up / fully paid" (German, Swiss German, French, Italian).
EXHAUSTED = re.compile(
    r"(schon|bereits|scho|ja scho)\s+([a-z]+\s+){0,2}(aufgebraucht|erreicht|ausgeschopft|ereckt|bezahlt|zahlt)"
    r"|(aufgebraucht|ausgeschopft) (ist|hab|habe)|vollstandig (bezahlt|erreicht)"
    r"|deja (\w+ ){0,2}(epuise|atteint|payee?)|epuisee?|gia (esaurit|raggiunt|pagat)"
)
# "I have already paid 150 of it this year" -> franchise_used_before. A payment verb is required, so
# "ich habe bereits eine Rechnung über 1000" is not read as "1000 already paid".
_AMT = "(?P<amt>" + AMOUNT[1:]
_PAID = r"(bezahlt|zahlt|paye|pagat\w*|angerechnet|beglichen)"
_ALREADY = r"(schon|bereits|scho|deja|gia)"
ALREADY_PAID = [
    re.compile(_ALREADY + r"\D{0,25}?" + _AMT + r"\D{0,25}?" + _PAID),   # schon 150 Franken bezahlt
    re.compile(_AMT + r"\D{0,20}?" + _ALREADY + r"\s+(\w+\s+){0,2}" + _PAID),  # 150 Fr. habe ich schon bezahlt
    re.compile(_ALREADY + r"\s+" + _PAID + r"\D{0,15}?" + _AMT),          # j'ai déjà payé 150 francs
]
DONT_KNOW = re.compile(r"weiss (es )?nicht|weiss nid|keine ahnung|ne sais pas|sais pas|non (lo )?so|unklar")
# "nothing paid yet this year" -> franchise_used_before = 0.
NOTHING_PAID = re.compile(
    r"(noch )?(nichts|nuet|nut|keine kosten)\b.{0,25}(bezahlt|zahlt|gsi)|noch nie beim arzt"
    r"|rien (encore )?paye|pas encore paye|niente|ancora nulla"
)
CHILD = re.compile(r"\b(kind|kinder|chind|sohn|tochter|enfant|fils|fille|bambin|figli)")
ADULT = re.compile(r"\b(erwachsen|adulte|adulto)")
# Bare follow-up answers such as "300", "300 Franken", "dreihundert Stutz".
BARE_AMOUNT = re.compile(r"^\D{0,25}?" + AMOUNT + r"\s*(franken|franke|stutz|francs|franchi|chf|fr\.?)?\W*$")
# Follow-ups that refer to the bill under discussion: "und wenn die Rechnung 2000 wäre?"
FOLLOW_UP = re.compile(r"^(und|aber|et|e|and)\b|wenn |et si |e se |what if")

# One targeted question per missing slot, in the order we ask.
ASK = {
    "bill": {"de": "Wie hoch ist der Rechnungsbetrag?", "fr": "Quel est le montant de la facture ?",
             "it": "Qual è l'importo della fattura?", "en": "How much is the bill?"},
    "franchise": {"de": "Wie hoch ist Ihre Franchise?", "fr": "Quel est le montant de votre franchise ?",
                  "it": "A quanto ammonta la sua franchigia?", "en": "How high is your deductible (Franchise)?"},
    "used": {"de": "Wie viel haben Sie in diesem Kalenderjahr schon an die Franchise bezahlt?",
             "fr": "Combien avez-vous déjà payé de votre franchise cette année civile ?",
             "it": "Quanto ha già pagato della franchigia in quest'anno civile?",
             "en": "How much of your deductible have you already paid this calendar year?"},
}
ASK_BOTH = {
    "de": "Wie hoch sind der Rechnungsbetrag und Ihre Franchise?",
    "fr": "Quel est le montant de la facture et celui de votre franchise ?",
    "it": "Qual è l'importo della fattura e quello della sua franchigia?",
    "en": "How much is the bill, and how high is your deductible (Franchise)?",
}
USED_ASSUMED = {
    "de": "Annahme: In diesem Kalenderjahr wurde noch nichts an die Franchise bezahlt (nicht angegeben).",
    "fr": "Hypothèse : rien n'a encore été payé sur la franchise cette année civile (non indiqué).",
    "it": "Ipotesi: quest'anno civile non è ancora stato pagato nulla della franchigia (non indicato).",
    "en": "Assumption: nothing has been paid towards the deductible this calendar year yet (not stated).",
}


@dataclass
class Slots:
    """What the user told us so far. None = not said yet."""

    franchise: float | None = None
    bill: float | None = None
    franchise_used_before: float | None = None
    person: str = "adult"

    def missing(self) -> list[str]:
        return [name for name in ("bill", "franchise") if getattr(self, name) is None]

    def split(self) -> CostSplit:
        used = self.franchise_used_before or 0.0
        return split_bill(self.bill, self.franchise, franchise_used_before=min(used, self.franchise),
                          person=self.person)


@dataclass
class Turn:
    """The decision for one user turn, handed to the pipeline."""

    intent: Intent
    calc: CostSplit | None = None
    ask: str | None = None            # the one targeted question for a clarify turn
    notes: list[str] = field(default_factory=list)  # extra assumptions to state in the answer
    search: str = ""                  # text to retrieve sources with (follow-ups reuse the topic)


@dataclass
class Conversation:
    slots: Slots = field(default_factory=Slots)
    history: list[dict] = field(default_factory=list)  # {"role": "user"|"assistant", "content": str}
    lang: str = "de"
    pending: str | None = None  # the slot we last asked for
    asked_used: bool = False    # we ask once for the franchise already paid this year, then assume 0
    own_bill: bool = False      # the user asked about a bill of their own, not a "nehmen wir an" example
    topic: str = ""             # last substantive question, used for retrieval on short follow-ups
    last_ask: str | None = None # the follow-up question of the latest turn (for UIs)

    def reset(self) -> None:
        self.__init__()

    # ------------------------------------------------------------------ turn logic
    def decide(self, question: str) -> Turn:
        """Classify one user turn in the context of the conversation and update the slots."""
        intent = classify(question)
        if intent.name == "clarify":
            self.own_bill = True
        if intent.name in ("refer_personal_data", "guardrail_recommendation"):
            # Safety routes stay stateless: nothing from these turns is remembered.
            return Turn(intent, search=question)

        q = words_to_digits(_fold(question))
        was_pending = self.pending
        bare = BARE_AMOUNT.match(q)
        answered_pending = False
        if bare and self.pending in ("bill", "franchise", "used"):
            value = _num(bare.group(1))
            if self.pending == "used":
                self.slots.franchise_used_before = value
            else:
                setattr(self.slots, self.pending, value)
            answered_pending = True
        else:
            self._merge(intent, q)
            if was_pending in ("bill", "franchise"):
                # "1000 Franken und Franchise 300": amounts without a keyword fill the slots we asked for.
                leftover = [x for x in intent.amounts if x not in (intent.franchise, intent.bill,
                                                                   self.slots.franchise_used_before)]
                for name in self.slots.missing():
                    if leftover:
                        setattr(self.slots, name, leftover.pop(0))
                        answered_pending = True

        if CHILD.search(q):
            self.slots.person = "child"
        elif ADULT.search(q):
            self.slots.person = "adult"

        substantive = not (bare or FOLLOW_UP.search(q)) or not self.topic
        if substantive and not answered_pending:
            self.topic = question
        search = question if substantive and not answered_pending else f"{self.topic} {question}"

        has_numbers = self.slots.bill is not None or self.slots.franchise is not None
        # A short answer to our question ("weiss nicht", "noch nichts bezahlt"), not a new question.
        short_reply = (was_pending is not None and len(q.split()) <= 8 and intent.name == "explain"
                       and bool(intent.amounts or DONT_KNOW.search(q) or NOTHING_PAID.search(q)))
        wants_amount = (intent.name in ("calculate", "clarify") or answered_pending or short_reply
                        or (has_numbers and bool(FOLLOW_UP.search(q)) and bool(intent.amounts)))
        if not wants_amount:
            self.pending = None
            return Turn(intent, search=search)

        missing = self.slots.missing()
        if missing:
            self.pending = missing[0]
            ask = ASK_BOTH if len(missing) == 2 else ASK[missing[0]]
            return Turn(Intent("clarify", self.slots.franchise, self.slots.bill, intent.amounts),
                        ask=ask.get(self.lang, ask["de"]), search=search)

        # A real bill of the user's own (not a "nehmen wir an" example): the result depends on how much
        # of the franchise is already paid this year (test case 4), so ask once before assuming 0.
        if (self.slots.franchise_used_before is None and self.own_bill and not self.asked_used
                and not DONT_KNOW.search(q)):
            self.pending, self.asked_used = "used", True
            return Turn(Intent("clarify", self.slots.franchise, self.slots.bill, intent.amounts),
                        ask=ASK["used"].get(self.lang, ASK["used"]["de"]), search=search)

        self.pending = None
        notes = []
        if self.slots.franchise_used_before is None:
            notes.append(USED_ASSUMED.get(self.lang, USED_ASSUMED["de"]))
        calc = self.slots.split()
        return Turn(Intent("calculate", self.slots.franchise, self.slots.bill, intent.amounts),
                    calc=calc, notes=notes, search=search)

    def _merge(self, intent: Intent, q: str) -> None:
        """Copy amounts named in this turn into the slots (newer values win)."""
        if intent.franchise is not None:
            self.slots.franchise = intent.franchise
        if intent.bill is not None:
            self.slots.bill = intent.bill
        for pattern in ALREADY_PAID:
            m = pattern.search(q)
            if m:
                self.slots.franchise_used_before = _num(m.group("amt"))
                return
        if EXHAUSTED.search(q):
            # Franchise not known yet: inf is capped to the franchise in Slots.split().
            self.slots.franchise_used_before = self.slots.franchise if self.slots.franchise is not None else float("inf")
        elif NOTHING_PAID.search(q):
            self.slots.franchise_used_before = 0.0

    # ------------------------------------------------------------------ history
    def remember(self, question: str, answer_text: str, intent: str) -> None:
        if intent == "refer_personal_data":
            return  # never store turns that may contain personal data
        self.history.append({"role": "user", "content": question})
        self.history.append({"role": "assistant", "content": answer_text})
        del self.history[:-MAX_HISTORY_TURNS]

    def recent(self) -> list[dict]:
        return list(self.history[-MAX_HISTORY_TURNS:])


def respond_stream(conv: Conversation, question: str, k: int | None = None, ui_lang: str | None = None) -> Iterator:
    """One chat turn: decide with the conversation state, then stream the pipeline's answer.

    `ui_lang`: the language picked in the chat window. It is the answer language unless the question is
    clearly written in another one (at least two function words of that language).
    """
    from .intents import _fold
    from .pipeline import LANG_WORDS, answer_stream, detect_langs

    question = (question or "").strip()
    lang, _ = detect_langs(question)
    words = re.findall(r"[a-z]+", _fold(question))
    count = lambda l: sum(w in LANG_WORDS.get(l, ()) for w in words)
    clear = count(lang) >= 2
    if ui_lang in LANG_WORDS and lang != ui_lang:
        # The picked language wins unless the question is clearly in another one: at least two function
        # words of it and clearly more than of the picked language (English questions with an "i" or a
        # Swiss place name were answered in German).
        if not (clear and count(lang) > 2 * count(ui_lang)):
            lang = ui_lang
    if not conv.history or (clear and len(question.split()) >= 4):
        conv.lang = lang  # short replies ("300 Franken") keep the conversation's language
    turn = conv.decide(question)
    conv.last_ask = turn.ask
    last = None
    for a in answer_stream(question, k=k, turn=turn, history=conv.recent(), lang=conv.lang):
        last = a
        yield a
    if last is not None:
        conv.remember(question, last.text, last.intent)


def respond(conv: Conversation, question: str, k: int | None = None, ui_lang: str | None = None):
    last = None
    for last in respond_stream(conv, question, k, ui_lang):
        pass
    return last
