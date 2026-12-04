"""Conservative single-turn calculation extraction; not a conversation-state replacement."""
import re

from .calculator import ADULT_FRANCHISES, CHILD_FRANCHISES, split_bill
from .intents import AMOUNT, _num
from .scope_policy import normalize


def checked_split(question, intent):
    """Return (split, problem). Unclear financial state is never silently guessed."""
    q = normalize(question)
    if re.search(r"(?<!\d)-\s*\d", q):
        return None, "conflict"
    if re.search(r"\b(?:no|nein|korrektur|correction|sorry|pardon)\b", q):
        return None, "conflict"
    ages = [int(n) for n in re.findall(r"\b(\d{1,3})\s*(?:jahre? alt|jahrig|years? old|ans|anni)\b", q)]
    child = bool(re.search(r"\b(?:kind|chind|enfant|child|bambino)\b", q))
    if len(set(ages)) > 1 or any(age > 120 for age in ages):
        return None, "age"
    if ages:
        if child and ages[0] >= 18:
            return None, "age"
        child = ages[0] < 18
    person = "child" if child else "adult"
    if intent.franchise not in (CHILD_FRANCHISES if child else ADULT_FRANCHISES):
        return None, "franchise"
    # Distinguish 'fully exhausted' from an explicitly stated partial payment.
    paid = re.search(r"(?:davon|bereits|schon|deja|already)\D{0,25}?" + AMOUNT
                     + r"\s*(?:franken|francs|chf)?\s*(?:bezahlt|gezahlt|paye|paid)", q)
    reverse = re.search(r"(?:deja paye|already paid|bereits bezahlt)\s*" + AMOUNT, q)
    match = paid or reverse
    exhausted = intent.franchise_exhausted and bool(re.search(
        r"erreicht|ereckt|aufgebraucht|ausgeschopft|epuise|atteint|esaurit|"
        r"vollstandig bezahlt|fully paid", q))
    if re.search(r"(?:nicht|not|pas).{0,12}(?:erreicht|paid|atteint)|etwas bezahlt|teilweise", q) and not match:
        return None, "used"
    used = _num(match.group(1)) if match else (intent.franchise if exhausted else 0)
    if match and re.search(r"selbstbehalt|quote.part|copay", q):
        return None, "used"  # ambiguous which annual allowance the payment belongs to
    if not match and not exhausted and re.search(
        r"bereits|schon|deja|already|noch offen|remaining", q
    ):
        return None, "used"
    if used < 0 or used > intent.franchise or intent.bill is None or intent.bill < 0:
        return None, "used"
    # Repeated keyword amounts/self-corrections need explicit confirmation.
    stated = re.findall(r"(?:franchise|franchigia|deductible)\D{0,15}?" + AMOUNT, q)
    if len({_num(n) for n in stated}) > 1:
        return None, "conflict"
    return split_bill(intent.bill, intent.franchise, franchise_used_before=used, person=person), None


def clarification(lang, problem):
    questions = {
        "used": ("Wie viel wurde in diesem erfundenen Beispiel bereits an die Jahresfranchise bezahlt?",
                 "Dans cet exemple fictif, combien a déjà été payé au titre de la franchise annuelle ?"),
        "age": ("Welches Alter gilt für die Person in diesem erfundenen Beispiel?",
                "Quel est l'âge de la personne dans cet exemple fictif ?"),
        "franchise": ("Welche gültige Jahresfranchise gilt für diese Altersgruppe im erfundenen Beispiel?",
                      "Quelle franchise annuelle valable pour cet âge s'applique à cet exemple fictif ?"),
        "conflict": ("Die Beträge sind nicht eindeutig: Können Sie die korrigierten Beträge für das erfundene Beispiel bestätigen?",
                     "Les montants sont ambigus : pouvez-vous confirmer les montants corrigés de cet exemple fictif ?"),
    }
    return questions[problem][1 if lang == "fr" else 0]


def calculation_text(calc, lang):
    """Financial output is rendered in code; no generated amount can replace these results."""
    from .calculator import chf
    if lang == "fr":
        return (f"Exemple simplifié : facture CHF {chf(calc.bill)}. "
                f"Part de franchise CHF {chf(calc.franchise_part)}, quote-part CHF {chf(calc.selbstbehalt_part)}. "
                f"Votre part : CHF {chf(calc.patient_total)} ; assurance : CHF {chf(calc.insurer_total)}. "
                f"Plafond annuel de quote-part : CHF {chf(calc.cap)}. "
                "Prestations reconnues uniquement, sans exceptions ni contribution hospitalière. "
                f"Quote-part antérieure utilisée : CHF {chf(calc.selbstbehalt_paid_before)}. "
                "Les paiements antérieurs non indiqués sont supposés nuls ; aucun compte n'est débité.")
    return "\n".join(calc.steps()) + (
        "\nVereinfachtes Beispiel: nur anerkannte Leistungen, keine Ausnahmen oder Spitalbeiträge. "
        f"Verwendeter bisheriger Selbstbehalt: CHF {chf(calc.selbstbehalt_paid_before)}. "
        "Nicht angegebene Vorzahlungen werden im Beispiel als null angenommen; keine Kontobuchung.")
