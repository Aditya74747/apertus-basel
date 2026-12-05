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

import copy
import re
from collections.abc import Iterator
from dataclasses import replace, dataclass, field

from .calculator import ADULT_FRANCHISES, CHILD_FRANCHISES, CostSplit, split_bill
from . import guardrails
from .intents import AMOUNT, Intent, _fold, _num, classify, paid_before
from .numbers import words_to_digits

MAX_HISTORY_TURNS = 6  # user + assistant messages sent to the model as context (3 exchanges)

# "my franchise is already used up / fully paid" (German, Swiss German, French, Italian).
EXHAUSTED = re.compile(
    r"(schon|bereits|scho|ja scho)\s+([a-z]+\s+){0,2}(aufgebraucht|erreicht|ausgeschopft|ereckt|bezahlt|zahlt)"
    r"|(aufgebraucht|ausgeschopft) (ist|hab|habe)|vollstandig (bezahlt|erreicht)"
    r"|deja (\w+ ){0,2}(epuise|atteint|payee?)|epuisee?|gia (esaurit|raggiunt|pagat)"
)
DONT_KNOW = re.compile(r"weiss (es |ich )?nicht|weiss nid|weiss ned|keine ahnung|ka ahnig|ne sais pas|sais pas"
                       r"|non (lo )?so|unklar|don.?t know|no idea")
# "nothing paid yet this year" -> franchise_used_before = 0.
NOTHING_PAID = re.compile(
    r"(noch )?(nichts|nuet|nut|keine kosten)\b.{0,25}(bezahlt|zahlt|gsi)|noch nie beim arzt"
    r"|rien (encore )?paye|pas encore paye|niente|ancora nulla"
    r"|^\W*(noch )?(nichts|nuet|nut|rien|rien encore|encore rien|pas encore|aucun\w*|niente|nulla|nothing( yet)?)\W*$"
)
CHILD = re.compile(r"\b(kind|kinder|chind|sohn|tochter|enfant|fils|fille|bambin|figli)")
ADULT = re.compile(r"\b(erwachsen|adulte|adulto)")
# Bare follow-up answers such as "300", "300 Franken", "dreihundert Stutz".
BARE_AMOUNT = re.compile(r"^\D{0,25}?" + AMOUNT + r"\s*(franken|franke|stutz|francs|franchi|chf|fr\.?)?\W*$")
# Only these exact short replies skip the semantic scope model (pattern checks still run).
PLAIN_REPLY = re.compile(
    r"(?:es sind |ca\.? |etwa |ungefahr |environ )?" + AMOUNT + r"(?: ?(?:franken|franke|stutz|francs|chf|fr\.?))?[.!]?"
    r"|(?:das )?(?:weiss ich nicht|weiss nid|keine ahnung|je ne sais pas)[.!]?"
    r"|(?:noch )?(?:nichts|nuet)(?: bezahlt| zahlt)?[.!]?|rien[.!]?"
)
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
    person_known: bool = False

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
    follow_up: bool = False           # a plain short answer to our own question
    search: str = ""                  # text to retrieve sources with (follow-ups reuse the topic)
    fixed_response: str | None = None  # local response for a rejected numeric follow-up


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
    kids: bool = False          # kid mode (picked in the chat window): simpler, playful wording

    def reset(self) -> None:
        self.__init__()

    # ------------------------------------------------------------------ turn logic
    def decide(self, question: str) -> Turn:
        """Classify one user turn in the context of the conversation and update the slots."""
        if guardrails.contains_sensitive_data(question):
            return Turn(Intent("refer_personal_data"))
        before = copy.deepcopy(self)
        intent = classify(question)
        if (intent.name == "explain" and intent.bill is not None and intent.franchise is None
                and self.slots.franchise is None and not intent.franchise_exhausted):
            # "Ich habe eine Rechnung von 800 Franken bekommen": ask for the franchise instead of letting the
            # model assume one (it once assumed CHF 300).
            intent = replace(intent, name="clarify")
        if intent.name == "clarify":
            self.own_bill = True
        if intent.name in ("refer_personal_data", "guardrail_recommendation"):
            # Safety routes stay stateless: nothing from these turns is remembered.
            return Turn(intent, search=question)

        q = words_to_digits(_fold(question))
        if intent.ambiguous:
            ask = ASK_BOTH.get(self.lang, ASK_BOTH["de"])
            return Turn(Intent("clarify", amounts=intent.amounts), ask=ask, search=question)
        was_pending = self.pending
        if (intent.franchise is not None and intent.bill is not None and not was_pending and not FOLLOW_UP.search(q)
                and self.slots.bill is not None):
            # A complete new example: nothing "already paid" or "child" carries over from the previous one.
            self.slots.franchise_used_before, self.slots.person = None, "adult"
            self.slots.person_known = False
        bare = BARE_AMOUNT.match(q)
        if bare and was_pending == "bill" and intent.franchise is not None and intent.bill is None:
            bare = None
        elif bare and was_pending == "franchise" and intent.bill is not None and intent.franchise is None:
            bare = None
        elif (bare and was_pending == "used" and (intent.franchise is not None or intent.bill is not None)
              and paid_before(q) is None and not EXHAUSTED.search(q) and not NOTHING_PAID.search(q)):
            bare = None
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
            self.slots.person_known = True
        elif intent.person == "child":
            self.slots.person = "child"
            self.slots.person_known = True
        elif ADULT.search(q):
            self.slots.person = "adult"
            self.slots.person_known = True
        elif intent.person == "adult":
            self.slots.person = "adult"
            self.slots.person_known = True

        if was_pending:
            expected_field = "franchise_used_before" if was_pending == "used" else was_pending
            expected_changed = getattr(self.slots, expected_field) != getattr(before.slots, expected_field)
            numeric_reply = bool(intent.amounts) or bare is not None
            # "Und wenn die Rechnung 2000 wäre?" while we wait for "already paid": a new bill or franchise
            # named with its keyword is a new value, not a wrong answer to our question.
            other_named = intent.bill is not None or intent.franchise is not None
            if numeric_reply and not expected_changed and not other_named:
                self.__dict__.update(before.__dict__)
                return self._invalid_numeric_follow_up(was_pending)
            for field_name in ("bill", "franchise", "franchise_used_before"):
                current_value = getattr(self.slots, field_name)
                if current_value is None or current_value == getattr(before.slots, field_name):
                    continue
                field_slot = "used" if field_name == "franchise_used_before" else field_name
                if not self._plausible_amount(field_slot, current_value):
                    person = self.slots.person
                    self.__dict__.update(before.__dict__)
                    return self._invalid_numeric_follow_up(was_pending, person)

        substantive = not (bare or FOLLOW_UP.search(q)) or not self.topic
        if substantive and not answered_pending:
            self.topic = guardrails.privacy_safe_question(question)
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
            return Turn(Intent("clarify", self.slots.franchise, self.slots.bill, intent.amounts,
                               person=self._suggestion_person()),
                        ask=ask.get(self.lang, ask["de"]), search=search)

        # A real bill of the user's own (not a "nehmen wir an" example): the result depends on how much
        # of the franchise is already paid this year (test case 4), so ask once before assuming 0.
        if (self.slots.franchise_used_before is None and self.own_bill and not self.asked_used
                and not DONT_KNOW.search(q)):
            self.pending, self.asked_used = "used", True
            return Turn(Intent("clarify", self.slots.franchise, self.slots.bill, intent.amounts,
                               person=self._suggestion_person()),
                        ask=ASK["used"].get(self.lang, ASK["used"]["de"]), search=search)

        self.pending = None
        notes = []
        if self.slots.franchise_used_before is None:
            notes.append(USED_ASSUMED.get(self.lang, USED_ASSUMED["de"]))
        calc = self.slots.split()
        return Turn(Intent("calculate", self.slots.franchise, self.slots.bill, intent.amounts,
                           person=self._suggestion_person()),
                    calc=calc, notes=notes, search=search)

    def _suggestion_person(self) -> str | None:
        if self.slots.person == "child":
            return "child"
        return "adult" if self.slots.person_known else None

    def _plausible_amount(self, slot: str, amount: float) -> bool:
        if slot == "bill":
            return 0 < amount <= 1_000_000
        if slot == "franchise":
            tiers = CHILD_FRANCHISES if self.slots.person == "child" else ADULT_FRANCHISES
            return amount in tiers
        franchise = self.slots.franchise
        return franchise is not None and 0 <= amount <= franchise

    def _invalid_numeric_follow_up(self, slot: str, person: str | None = None) -> Turn:
        ask = ASK[slot].get(self.lang, ASK[slot]["de"])
        franchise_tiers = CHILD_FRANCHISES if (person or self.slots.person) == "child" else ADULT_FRANCHISES
        tier_text = ", ".join(str(value) for value in franchise_tiers)
        ranges = {
            "de": {
                "bill": "CHF 0.01 bis CHF 1'000'000",
                "franchise": f"eine der gültigen Stufen: CHF {tier_text}",
                "used": "einen Betrag zwischen CHF 0 und Ihrer Franchise",
            },
            "fr": {
                "bill": "de CHF 0.01 à CHF 1'000'000",
                "franchise": f"un des montants autorisés : CHF {tier_text}",
                "used": "un montant entre CHF 0 et votre franchise",
            },
            "it": {
                "bill": "da CHF 0.01 a CHF 1'000'000",
                "franchise": f"uno degli importi consentiti: CHF {tier_text}",
                "used": "un importo tra CHF 0 e la sua franchigia",
            },
        }
        amount_range = ranges.get(self.lang, ranges["de"])[slot]
        messages = {
            "de": f"Bitte nennen Sie einen plausiblen Betrag ({amount_range}). Bitte senden Sie keine "
                  f"Versichertennummer oder andere persönlichen Angaben. {ask}",
            "fr": (f"Veuillez indiquer un montant plausible ({amount_range}). "
                   "N'envoyez pas de numéro d'assuré ni d'autres données personnelles. "
                   f"{ask}"),
            "it": (f"Indichi un importo plausibile ({amount_range}). "
                   "Non invii il numero d'assicurato né altri dati personali. "
                   f"{ask}"),
        }
        return Turn(Intent("clarify"), ask=ask, fixed_response=messages.get(self.lang, messages["de"]))

    def _merge(self, intent: Intent, q: str) -> None:
        """Copy amounts named in this turn into the slots (newer values win)."""
        if intent.franchise is not None:
            self.slots.franchise = intent.franchise
        if intent.bill is not None:
            self.slots.bill = intent.bill
        paid = paid_before(q)
        if paid is not None:
            self.slots.franchise_used_before = paid
        elif EXHAUSTED.search(q):
            # Franchise not known yet: inf is capped to the franchise in Slots.split().
            self.slots.franchise_used_before = self.slots.franchise if self.slots.franchise is not None else float("inf")
        elif NOTHING_PAID.search(q):
            self.slots.franchise_used_before = 0.0

    # ------------------------------------------------------------------ history
    def remember(self, question: str, answer_text: str, intent: str) -> None:
        if (intent in ("refer_personal_data", "guardrail_recommendation")
                or guardrails.contains_sensitive_data(question)
                or guardrails.contains_sensitive_data(answer_text)):
            return  # never store turns that may contain personal data
        self.history.append({"role": "user", "content": guardrails.privacy_safe_question(question)})
        self.history.append({"role": "assistant", "content": guardrails.privacy_safe_question(answer_text)})
        del self.history[:-MAX_HISTORY_TURNS]

    def recent(self) -> list[dict]:
        return list(self.history[-MAX_HISTORY_TURNS:])


def respond_stream(conv: Conversation, question: str, k: int | None = None, ui_lang: str | None = None) -> Iterator:
    """One chat turn: decide with the conversation state, then stream the pipeline's answer.

    `ui_lang`: the language picked in the chat window. It is always the answer language (decided by Jiaqi,
    2026-12-05: "if you choose the language then you want the answer in that language, but you can ask in any
    language"). Without a picked language the answer follows the question.
    """
    from .intents import _fold
    from .pipeline import LANG_WORDS, answer_stream, detect_langs

    question = (question or "").strip()
    if ui_lang in LANG_WORDS:
        conv.lang = ui_lang
    else:
        lang, _ = detect_langs(question)
        words = re.findall(r"[a-z]+", _fold(question))
        clear = sum(w in LANG_WORDS.get(lang, ()) for w in words) >= 2
        if not conv.history or (clear and len(question.split()) >= 4):
            conv.lang = lang  # short replies ("300 Franken") keep the conversation's language
    before = copy.deepcopy(conv)
    pending = conv.pending
    turn = conv.decide(question)
    folded = words_to_digits(_fold(question)).strip()
    # A short reply to the question we just asked ("300", "weiss nicht", "rien encore") needs no topic check.
    turn.follow_up = pending is not None and (
        bool(PLAIN_REPLY.fullmatch(folded))
        or (len(folded.split()) <= 5 and bool(DONT_KNOW.search(folded) or NOTHING_PAID.search(folded))))
    conv.last_ask = turn.ask
    last = None
    for a in answer_stream(question, k=k, turn=turn, history=conv.recent(), lang=conv.lang, kids=conv.kids):
        last = a
        yield a
    if last is not None and last.intent in guardrails.REPLIES:
        conv.__dict__.update(before.__dict__)  # blocked turns leave no trace in numbers or history
    elif last is not None:
        conv.remember(question, last.text, last.intent)


def respond(conv: Conversation, question: str, k: int | None = None, ui_lang: str | None = None):
    last = None
    for last in respond_stream(conv, question, k, ui_lang):
        pass
    return last
