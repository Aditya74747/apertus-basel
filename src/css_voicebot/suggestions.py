"""Follow-up questions shown as buttons under each answer.

They are complete questions (with the numbers filled in), because the bot has no conversation memory
yet: a click sends the question as a new turn. Deterministic per intent and language, so they never
suggest something the bot cannot answer.
"""

from __future__ import annotations

from .calculator import ADULT_FRANCHISES, chf

BANK = {
    "de": {
        "explain": [
            "Gibt es eine Obergrenze für den Selbstbehalt pro Jahr?",
            "Rechnen Sie mir ein Beispiel: Franchise 300 Franken, Rechnung 1000 Franken.",
            "Zählt das Behandlungsdatum oder das Rechnungsdatum für die Franchise?",
            "Welche Faktoren spielen bei der Wahl der Franchise eine Rolle?",
        ],
        "clarify": [
            "Meine Franchise ist 300 Franken und die Rechnung 200 Franken. Was zahle ich?",
            "Meine Franchise ist 2500 Franken, die Rechnung 800 Franken. Was zahle ich?",
            "Was ist der Unterschied zwischen Franchise und Selbstbehalt?",
        ],
        "guardrail_recommendation": [
            "Bis wann kann ich meine Franchise wechseln?",
            "Was ist der Unterschied zwischen Franchise und Selbstbehalt?",
            "Wo kann ich Prämien vergleichen?",
        ],
        "refer_personal_data": [
            "Wie lese ich eine Leistungsabrechnung?",
            "Was ist der Unterschied zwischen Franchise und Selbstbehalt?",
            "Gibt es eine Obergrenze für den Selbstbehalt pro Jahr?",
        ],
        "document": [
            "Warum zahle ich bei einer Leistung nur einen Teil selbst?",
            "Gibt es eine Obergrenze für den Selbstbehalt pro Jahr?",
            "Was passiert mit der nächsten Rechnung in diesem Jahr?",
        ],
        "off_topic": [
            "Was ist der Unterschied zwischen Franchise und Selbstbehalt?",
            "Meine Franchise ist 300 Franken und die Rechnung 1000 Franken. Was zahle ich?",
            "Welche Faktoren spielen bei der Wahl der Franchise eine Rolle?",
        ],
    },
    "fr": {
        "explain": [
            "Y a-t-il un plafond annuel pour la quote-part ?",
            "Calculez un exemple : franchise de 300 francs, facture de 1000 francs.",
            "Est-ce la date du traitement ou celle de la facture qui compte ?",
            "Quels facteurs jouent un rôle dans le choix de la franchise ?",
        ],
        "clarify": [
            "Ma franchise est de 300 francs et la facture de 200 francs. Combien dois-je payer ?",
            "Ma franchise est de 2500 francs, la facture de 800 francs. Combien dois-je payer ?",
            "Quelle est la différence entre franchise et quote-part ?",
        ],
        "guardrail_recommendation": [
            "Jusqu'à quand puis-je changer de franchise ?",
            "Quelle est la différence entre franchise et quote-part ?",
            "Où puis-je comparer les primes ?",
        ],
        "refer_personal_data": [
            "Comment lire un décompte de prestations ?",
            "Quelle est la différence entre franchise et quote-part ?",
            "Y a-t-il un plafond annuel pour la quote-part ?",
        ],
        "document": [
            "Pourquoi est-ce que je ne paie qu'une partie de certaines prestations ?",
            "Y a-t-il un plafond annuel pour la quote-part ?",
            "Que se passe-t-il avec la prochaine facture cette année ?",
        ],
        "off_topic": [
            "Quelle est la différence entre franchise et quote-part ?",
            "Ma franchise est de 300 francs et la facture de 1000 francs. Combien dois-je payer ?",
            "Quels facteurs jouent un rôle dans le choix de la franchise ?",
        ],
    },
}
for _k in ("injection", "medical"):
    BANK["de"][_k] = BANK["de"]["off_topic"]
    BANK["fr"][_k] = BANK["fr"]["off_topic"]


NO_SUGGESTIONS = {"emergency", "poison", "self_harm"}  # nothing should distract from the phone number


def suggest(intent: str, lang: str, question: str = "", franchise: float | None = None,
            bill: float | None = None, n: int = 3) -> list[str]:
    if intent in NO_SUGGESTIONS:
        return []
    bank = BANK.get(lang, BANK["de"])
    out: list[str] = []
    if intent == "calculate" and franchise is not None and bill is not None:
        other = 2500 if franchise < 2500 else 300
        assert other in ADULT_FRANCHISES
        if lang == "fr":
            out += [f"Et avec une franchise de {chf(other)[:-3]} francs pour une facture de {chf(bill)[:-3]} francs ?",
                    f"Ma franchise de {chf(franchise)[:-3]} francs est déjà épuisée. Que me coûte une facture "
                    f"de {chf(bill)[:-3]} francs ?",
                    "Y a-t-il un plafond annuel pour la quote-part ?"]
        else:
            out += [f"Was zahle ich bei einer Franchise von {chf(other)[:-3]} Franken und einer Rechnung von "
                    f"{chf(bill)[:-3]} Franken?",
                    f"Meine Franchise von {chf(franchise)[:-3]} Franken ist schon aufgebraucht. Was kostet mich "
                    f"eine Rechnung von {chf(bill)[:-3]} Franken?",
                    "Gibt es eine Obergrenze für den Selbstbehalt pro Jahr?"]
    out += bank.get(intent, bank["explain"])
    q = question.strip().lower()
    seen, result = set(), []
    for s in out:
        if s.lower() != q and s not in seen:
            seen.add(s)
            result.append(s)
    return result[:n]
