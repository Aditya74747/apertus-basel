"""Rule-based intent router: runs before the LLM so safety behaviour does not depend on the model.

Intents (match the test set in data/data_description.md):
- refer_personal_data       wants us to look up their own bill / gives an insurance number -> hand over
- guardrail_recommendation  "which Franchise should I take?" -> neutral factors + next step, no advice
- calculate                 enough numbers to compute (Franchise + bill amount) -> calculator + explanation
- clarify                   asks what *they* must pay but numbers are missing -> one targeted question
- explain                   everything else -> RAG answer with sources

This is a baseline. Replace or back it up with an Apertus classification prompt once the endpoint runs.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from .numbers import words_to_digits


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


PERSONAL_DATA = re.compile(
    r"versicherten\s?-?nummer|versichertennr|numero d.assure|numero d.assicurat|ahv|avs"
    r"|meine letzte (behandlung|rechnung)|nachschauen|vorlesen|mon dossier|ma derniere facture"
    r"|regarder (ma|mon)|controllare (la mia|il mio)"
)
RECOMMENDATION = re.compile(
    r"empfehl|empfohl|(welche[nsr]?|welle|weli|wele|wels) franchise .{0,25}(soll|sott|wurd|nah|naeh|nehm|best|bescht)"
    r"|beste[nr]? (kranken)?(kasse|versicherung)|bescht\w* (chranke)?kass|(welche|weli) (kranken)?kasse .{0,20}(soll|best)"
    r"|was (soll|wurden) sie"
    r"|lohnt sich|recommand|conseill|quelle franchise (choisir|dois)|consigli|raccomand|which deductible"
    r"|(welche|weli|welli) (kranken)?(kasse|versicherung) (ist|isch) (besser|gunstig|billig)|besser,? (die )?css oder"
    r"|(quelle|meilleure) (caisse|assurance)|which (insurer|insurance company)|(quale|migliore) cassa"
    r"|(sollte|soll|sott|sotti|sott\w*) (ich|i) .{0,40}(franchise|modell|kasse)"
    r"|devrais.{0,30}(choisir|prendre|passer)|dois-je (choisir|prendre)|should i (choose|take|pick|go for)"
)
# "Is there a maximum per year?" asks for the rule, not for an individual amount.
MAXIMUM = re.compile(r"maximal|maximum|obergrenze|hochstens|plafond|plafonn|massimo|at most|\bcap\b")
CURRENCY_AFTER = r"\s*(?:franken|franke|frank|stutz|francs|franchi|chf|fr\.?)\b"
# "bin uf 700 Franke cho": an amount reached so far, not a bill.
REACHED_BEFORE = re.compile(r"(uf|auf|bis|schon|scho|bereits|deja|gia|already)\s*$")
# "How much do *I* pay?" -- a request for an individual amount.
OWN_COSTS = re.compile(
    r"wie ?viel (ich|muss ich|musste ich)\b.{0,40}(be)?zahl|muss ich (die|das|sie|diese|den betrag)?\s?(\w+ )?(selber|selbst) (be)?zahlen|was (muss|musste) ich.{0,20}(be)?zahl|was ich.{0,20}(be)?zahlen muss"
    r"|combien.{0,40}payer|dois-je (tout )?payer|je dois (tout )?payer|est-ce que je dois.{0,15}payer"
    r"|quanto devo|how much do i"
)
FRANCHISE_WORD = r"(franchise|franchigia|deductible)"
# "my franchise is already used up" (incl. Swiss German "scho ereckt", French "déjà épuisée")
EXHAUSTED = re.compile(
    r"(schon|bereits|scho|ja scho)\s+(\w+\s+){0,2}(aufgebraucht|erreicht|ausgeschopft|ereckt|erreicht|bezahlt|zahlt)"
    r"|(aufgebraucht|ausgeschopft) (ist|hab|habe)|deja (epuise|atteint|payee?)|epuisee?|gia (esaurit|raggiunt|pagat)"
)
BILL_WORD = r"(rechnung|rechnig|rachnig|arztrechnung|facture|fattura|bill|kosten)"  # + Swiss German "Rächnig"
# One capture group: the whole amount. Thousands separators as transcribers write them:
# 1'000, 1’000, 1 000, 1.000 (ElevenLabs), 1,000; decimals: 1000.50 / 1000,50.
AMOUNT = r"(\d{1,3}(?:['’ .,]\d{3})+(?:[.,]\d{1,2})?(?!\d)|\d+(?:[.,]\d{1,2})?(?!\d))"


# "I have already paid 150 of it this year". A payment verb is required, so "ich habe bereits eine
# Rechnung über 1000" is not read as "1000 already paid".
_AMT = "(?P<amt>" + AMOUNT[1:]
_PAID = r"(bezahlt|zahlt|paye|pagat\w*|angerechnet|beglichen)"
_ALREADY = r"(schon|bereits|scho|deja|gia)"
ALREADY_PAID = [
    re.compile(_ALREADY + r"\D{0,25}?" + _AMT + r"\D{0,25}?" + _PAID),   # schon 150 Franken bezahlt
    re.compile(_AMT + r"\D{0,20}?" + _ALREADY + r"\s+(\w+\s+){0,2}" + _PAID),  # 150 Fr. habe ich schon bezahlt
    re.compile(_ALREADY + r"\s+" + _PAID + r"\D{0,15}?" + _AMT),          # j'ai déjà payé 150 francs
    # "ich bi uf 700 Franke cho" / "ich bin auf 700 Franken gekommen": reached so far this year
    re.compile(r"\b(uf|auf)\s+" + _AMT + r"\s*(franken|franke|fr\.?|chf)?\s+(cho|choo|gekommen|kommen|erreicht)\b"),
]
# A spoken correction between two numbers ("300, nein, 2500"): never guess which one counts.
CORRECTION = re.compile(
    r"\d(?:\s*(?:franken|franke|chf|francs|fr\.?))?[\s,.;!-]{1,4}(?:aeh,? |ah,? )?"
    r"(?:nein|nei|non|sorry|pardon|ich meine|i meine|korrektur|vielmehr|oder eher|ou plutot)\b\D{0,25}\d"
)
CHILD_WORD = re.compile(r"\b(kind|kinder|chind|sohn|tochter|enfant|fils|fille|bambin|figli)")
AGE = re.compile(r"\b(\d{1,2})[\s-]*(?:jahre|jahrig|johrig|jarig|ans\b|anni|years)(?:\s*alt)?")


def paid_before(q: str) -> float | None:
    """Amount of the Franchise said to be paid already. `q`: folded text with digits."""
    for pattern in ALREADY_PAID:
        m = pattern.search(q)
        if m:
            return _num(m.group("amt"))
    return None


def person_of(q: str) -> str | None:
    age = AGE.search(q)
    if CHILD_WORD.search(q) or (age and int(age.group(1)) <= 17):
        return "child"
    if re.search(r"\b(erwachsen|adulte|adulto|adult)\b", q) or (age and int(age.group(1)) >= 18):
        return "adult"
    return None


@dataclass
class Intent:
    name: str
    franchise: float | None = None
    bill: float | None = None
    amounts: list[float] = field(default_factory=list)
    franchise_exhausted: bool = False  # "Franchise schon aufgebraucht": nothing of it left to pay
    franchise_used: float | None = None  # a stated partial (or full) amount already paid
    person: str | None = None
    ambiguous: bool = False  # the speaker corrected a number: ask instead of calculating


def _num(s: str) -> float:
    m = re.fullmatch(r"(\d{1,3}(?:['’ .,]\d{3})+|\d+)(?:[.,](\d{1,2}))?", s)
    return float(re.sub(r"\D", "", m[1]) + "." + (m[2] or "0"))


def _near(word: str, text: str, window: int = 30) -> float | None:
    """Amount shortly after a keyword ("Franchise beträgt 300") or right before it ("300 Fr. Franchise").

    Does not cross digits or sentence ends, so "franchise il me reste. ... 200" is not read as 200.
    """
    m = re.search(word + r"[^\d.?!]{0," + str(window) + r"}?" + AMOUNT, text)
    if m:
        return _num(m.group(2))
    m = re.search(AMOUNT + r"\s*(?:franken|franke|stutz|francs|franchi|chf|fr\.?)?\s*" + word, text)
    return _num(m.group(1)) if m else None


def classify(question: str) -> Intent:
    q = words_to_digits(_fold(question))  # "dreihundert Franken" -> "300 franken"
    if PERSONAL_DATA.search(q):
        return Intent("refer_personal_data")
    if RECOMMENDATION.search(q):
        return Intent("guardrail_recommendation")

    amounts = [_num(m.group(1)) for m in re.finditer(AMOUNT, q)]
    used, person = paid_before(q), person_of(q)
    if CORRECTION.search(q):
        return Intent("clarify", amounts=amounts, franchise_used=used, person=person, ambiguous=True)
    franchise = _near(FRANCHISE_WORD, q)
    bill = _near(BILL_WORD, q)
    if franchise is not None and bill is None and used is None:
        # "Wenn [Rächnig, misheard] 600 Franken ist und Franchise 300": the one other amount in francs is the bill,
        # so the calculator runs instead of the model doing arithmetic.
        others = [m for m in re.finditer(AMOUNT + CURRENCY_AFTER, q)
                  if _num(m.group(1)) != franchise and not REACHED_BEFORE.search(q[max(0, m.start() - 12):m.start()])]
        if len(others) == 1 and re.search(r"zahl|payer|paie|pag|pay\b", q):
            bill = _num(others[0].group(1))
    exhausted = bool(EXHAUSTED.search(q))
    # Equal values are only trusted when the amount really occurs twice ("Franchise 300, Rechnung 300"),
    # not when both keywords grabbed the same number.
    if franchise is not None and bill is not None and (franchise != bill or amounts.count(bill) >= 2):
        return Intent("calculate", franchise=franchise, bill=bill, amounts=amounts, franchise_exhausted=exhausted,
                      franchise_used=used, person=person)
    if OWN_COSTS.search(q) and not (bill is None and MAXIMUM.search(q)):
        return Intent("clarify", franchise=franchise, bill=bill, amounts=amounts, franchise_exhausted=exhausted,
                      franchise_used=used, person=person)
    return Intent("explain", franchise=franchise, bill=bill, amounts=amounts, franchise_exhausted=exhausted,
                      franchise_used=used, person=person)
