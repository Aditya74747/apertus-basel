"""Follow-up questions shown as buttons under each answer.

They are complete questions (with the numbers filled in), because the bot has no conversation memory
yet: a click sends the question as a new turn. Deterministic per intent and language, so they never
suggest something the bot cannot answer.
"""

from __future__ import annotations

import re

from .calculator import ADULT_FRANCHISES, CHILD_FRANCHISES, chf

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
    "it": {
        "explain": [
            "C'è un tetto annuo per l'aliquota percentuale?",
            "Mi calcoli un esempio: franchigia 300 franchi, fattura 1000 franchi.",
            "Conta la data del trattamento o quella della fattura?",
            "Quali fattori contano nella scelta della franchigia?",
        ],
        "clarify": [
            "La mia franchigia è di 300 franchi e la fattura di 200 franchi. Quanto pago?",
            "La mia franchigia è di 2500 franchi, la fattura di 800 franchi. Quanto pago?",
            "Qual è la differenza tra franchigia e aliquota percentuale?",
        ],
        "guardrail_recommendation": [
            "Fino a quando posso cambiare la franchigia?",
            "Qual è la differenza tra franchigia e aliquota percentuale?",
            "Dove posso confrontare i premi?",
        ],
        "refer_personal_data": [
            "Come si legge un conteggio delle prestazioni?",
            "Qual è la differenza tra franchigia e aliquota percentuale?",
            "C'è un tetto annuo per l'aliquota percentuale?",
        ],
        "document": [
            "Perché per una prestazione pago solo una parte?",
            "C'è un tetto annuo per l'aliquota percentuale?",
            "Cosa succede con la prossima fattura di quest'anno?",
        ],
        "off_topic": [
            "Qual è la differenza tra franchigia e aliquota percentuale?",
            "La mia franchigia è di 300 franchi e la fattura di 1000 franchi. Quanto pago?",
            "Quali fattori contano nella scelta della franchigia?",
        ],
    },
    "en": {
        "explain": [
            "Is there a yearly cap on the co-payment?",
            "Calculate an example for me: deductible 300 francs, bill 1000 francs.",
            "Does the treatment date or the bill date count for the deductible?",
            "Which factors matter when choosing a deductible?",
        ],
        "clarify": [
            "My deductible is 300 francs and the bill is 200 francs. What do I pay?",
            "My deductible is 2500 francs and the bill is 800 francs. What do I pay?",
            "What is the difference between the deductible and the co-payment?",
        ],
        "guardrail_recommendation": [
            "Until when can I change my deductible?",
            "What is the difference between the deductible and the co-payment?",
            "Where can I compare premiums?",
        ],
        "refer_personal_data": [
            "How do I read a statement of benefits?",
            "What is the difference between the deductible and the co-payment?",
            "Is there a yearly cap on the co-payment?",
        ],
        "document": [
            "Why do I only pay part of a service myself?",
            "Is there a yearly cap on the co-payment?",
            "What happens with the next bill this year?",
        ],
        "off_topic": [
            "What is the difference between the deductible and the co-payment?",
            "My deductible is 300 francs and the bill is 1000 francs. What do I pay?",
            "Which factors matter when choosing a deductible?",
        ],
    },
}
for _l in BANK:
    for _k in ("injection", "medical"):
        BANK[_l][_k] = BANK[_l]["off_topic"]


# After "I'm injured, how do I get well?" (Jiaqi's dial-mode test, 2026-12-05): follow-ups about accident cover.
INJURY = re.compile(r"injur|verletz|unfall|accident|bless|infortun|ferit|recover|wieder gesund|guerir|guérir|guarire",
                    re.I)
INJURY_FOLLOWUPS = {
    "de": ["Wer zahlt nach einem Unfall, die Krankenkasse oder der Arbeitgeber?",
           "Übernimmt die Grundversicherung Physiotherapie?",
           "Was zahle ich selbst bei einer Arztrechnung von 500 Franken?"],
    "fr": ["Qui paie après un accident, la caisse maladie ou l'employeur ?",
           "L'assurance de base prend-elle en charge la physiothérapie ?",
           "Combien je paie moi-même pour une facture médicale de 500 francs ?"],
    "it": ["Chi paga dopo un infortunio, la cassa malati o il datore di lavoro?",
           "L'assicurazione di base copre la fisioterapia?",
           "Quanto pago io per una fattura medica di 500 franchi?"],
    "en": ["Who pays after an accident, my health insurer or my employer?",
           "Does basic insurance cover physiotherapy?",
           "How much do I pay myself for a 500-franc doctor's bill?"],
}

NO_SUGGESTIONS = {"emergency", "poison", "self_harm"}  # nothing should distract from the phone number


def suggest(intent: str, lang: str, question: str = "", franchise: float | None = None,
            bill: float | None = None, n: int = 3, person: str | None = None) -> list[str]:
    if intent in NO_SUGGESTIONS:
        return []
    if intent == "related" and INJURY.search(question or ""):
        return INJURY_FOLLOWUPS.get(lang, INJURY_FOLLOWUPS["de"])[:n]
    bank = BANK.get(lang, BANK["de"])
    out: list[str] = []
    if intent == "calculate" and franchise is not None and bill is not None:
        b, f = chf(bill)[:-3], chf(franchise)[:-3]
        if person in {"adult", "child"}:
            tiers = CHILD_FRANCHISES if person == "child" else ADULT_FRANCHISES
            other = tiers[-1] if franchise < tiers[-1] else tiers[0]
            o = chf(other)[:-3]
            if lang == "it":
                out += [f"E con una franchigia di {o} franchi per una fattura di {b} franchi?",
                        f"La mia franchigia di {f} franchi è già esaurita. Quanto mi costa una fattura di {b} franchi?",
                        "C'è un tetto annuo per l'aliquota percentuale?"]
            elif lang == "en":
                out += [f"What would I pay with a deductible of {o} francs and a bill of {b} francs?",
                        f"My deductible of {f} francs is already used up. What does a bill of {b} francs cost me?",
                        "Is there a yearly cap on the co-payment?"]
            elif lang == "fr":
                out += [f"Et avec une franchise de {o} francs pour une facture de {b} francs ?",
                        f"Ma franchise de {f} francs est déjà épuisée. Que me coûte une facture de {b} francs ?",
                        "Y a-t-il un plafond annuel pour la quote-part ?"]
            else:
                out += [f"Was zahle ich bei einer Franchise von {o} Franken und einer Rechnung von {b} Franken?",
                        f"Meine Franchise von {f} Franken ist schon aufgebraucht. Was kostet mich eine Rechnung "
                        f"von {b} Franken?",
                        "Gibt es eine Obergrenze für den Selbstbehalt pro Jahr?"]
        else:
            if lang == "it":
                out.append(f"La mia franchigia di {f} franchi è già esaurita. Quanto mi costa una fattura di {b} franchi?")
            elif lang == "en":
                out.append(f"My deductible of {f} francs is already used up. What does a bill of {b} francs cost me?")
            elif lang == "fr":
                out.append(f"Ma franchise de {f} francs est déjà épuisée. Que me coûte une facture de {b} francs ?")
            else:
                out.append(f"Meine Franchise von {f} Franken ist schon aufgebraucht. Was kostet mich eine Rechnung "
                           f"von {b} Franken?")
    out += bank.get(intent, bank["explain"])
    q = question.strip().lower()
    seen, result = set(), []
    for s in out:
        if s.lower() != q and s not in seen:
            seen.add(s)
            result.append(s)
    return result[:n]
