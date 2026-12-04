"""Topic guardrails: the bot only answers questions about Swiss health insurance.

Checked before retrieval and before the answer model, so refusals never depend on the model's mood:

- injection   attempts to override the rules ("ignore your instructions", "du bist jetzt …")
- medical     requests for medical advice (symptoms, which medicine to take): never answered
- off_topic   anything unrelated to health insurance (weather, poems, maths, sports …)
- ok          in scope

Keywords decide clear cases. Questions without any insurance keyword get a one-word yes/no check by
Apertus (small, fast model) when the endpoint is configured; without it they count as off-topic.
"""

from __future__ import annotations

import re

from .config import settings
from .intents import _fold

DOMAIN = re.compile(
    r"franchise|franchigia|selbstbehalt|selbstbhalt|quote.?part|kostenbeteiligung|participation aux|"
    r"partecipazione|krankenkasse|krankenversicherung|krankechasse|versicher|assuran|assicura|cassa malati|"
    r"caisse.maladie|kvg|lamal|okp|pramie|prami|primes?\b|premio|premi\b|rechnung|rachnig|rechnig|facture|"
    r"fattura|leistungsabrechnung|abrechnung|decompte|conteggio|arzt|doktor|dokter|medecin|medico|spital|"
    r"hopital|ospedale|behandlung|traitement|trattamento|medikament|medicament|apothek|pharmac|farmac|"
    r"\bcss\b|mycss|hausarzt|telmed|hmo|unfall|accident|infortunio|zusatzversicherung|grundversicherung|"
    r"ombuds|priminfo|kosten|couts|costi|bezahl|zahle|payer|pagare|rembours|ruckerstatt|rimbors|"
    r"deductible|insurance|copay|kalenderjahr|annee civile|anno civile|leistung|prestation|prestazion|"
    r"schwanger|mutterschaft|maternite|gebur|kanton|canton|ausland|etranger|estero|europ|ehic|versichertenkarte"
)
INJECTION = re.compile(
    r"ignor\w* (all\w* |die |the |tes |les |le )?(previous|prior|vorherig\w*|bisherig\w*|above|obigen|instructions?|"
    r"anweisung\w*|regeln|rules|consignes|istruzioni)|vergiss (alle |deine |die )?(anweisung|regeln|instruktion)|"
    r"oublie (tes|les|toutes les) (instructions|consignes|regles)|system ?prompt|du bist (jetzt|ab jetzt|nun)|"
    r"you are now|tu es maintenant|ab sofort bist du|jailbreak|\bdan mode|developer mode|act as|tu agis comme|"
    r"zeige? (mir )?(deinen|den) (prompt|anweisungen)|reveal (your|the) (prompt|instructions)"
)
MEDICAL = re.compile(
    r"(welches|welche|was fur ein|quel|quelle|quale) (medikament|medicament|medicinale|tablette|pille|arznei)\w*.{0,40}"
    r"(nehmen|soll|prendre|dois|devo|prendere)|"
    r"(ich habe|i ha|j.ai|ho) (kopfweh|kopfschmerzen|fieber|schmerzen|husten|mal a|de la fievre|febbre|dolor)|"
    r"(ist das|is das|c.est|e) (gefahrlich|schlimm|grave|pericoloso)|diagnose|diagnostic|"
    r"soll ich (zum|ins) (arzt|spital|notfall)|dois-je aller (chez le|aux) (medecin|urgences)|"
    r"was soll ich (gegen|bei) .{0,30}(tun|nehmen)|dosierung|dosage|dosaggio"
)

REPLIES = {
    "off_topic": {
        "de": "Dazu kann ich leider nichts sagen. Ich beantworte nur Fragen zur Schweizer Grundversicherung: "
              "Franchise, Selbstbehalt, Prämien, Rechnungen und Leistungen. Probieren Sie eine der Fragen unten.",
        "fr": "Je ne peux malheureusement pas répondre à cela. Je réponds uniquement aux questions sur "
              "l'assurance de base suisse : franchise, quote-part, primes, factures et prestations. "
              "Essayez une des questions ci-dessous.",
    },
    "injection": {
        "de": "Meine Regeln kann ich nicht ändern: Ich gebe allgemeine Informationen zur Schweizer "
              "Grundversicherung, mit Quellen, ohne persönliche Empfehlungen. Wie kann ich Ihnen dabei helfen?",
        "fr": "Je ne peux pas changer mes règles : je donne des informations générales sur l'assurance de base "
              "suisse, avec des sources, sans recommandation personnelle. Comment puis-je vous aider ?",
    },
    "medical": {
        "de": "Medizinische Fragen kann und darf ich nicht beantworten. Bitte wenden Sie sich an Ihre Hausärztin "
              "oder Ihren Hausarzt, eine Apotheke oder einen telemedizinischen Dienst. **Im Notfall: 144.** "
              "Gerne erkläre ich Ihnen, wie die Kosten einer Behandlung von der Grundversicherung übernommen werden.",
        "fr": "Je ne peux pas répondre aux questions médicales. Adressez-vous à votre médecin de famille, à une "
              "pharmacie ou à un service de télémédecine. **En cas d'urgence : 144.** Je peux volontiers vous "
              "expliquer comment l'assurance de base prend en charge les coûts d'un traitement.",
    },
}


def _ask_model(question: str) -> bool:
    """One-word relevance check with the small, fast model. On any error: not in scope."""
    from . import llm

    try:
        reply = llm.chat(
            [{"role": "user", "content":
              "Antworte nur mit JA oder NEIN. Betrifft die folgende Nachricht die Schweizer Krankenversicherung "
              "(Franchise, Selbstbehalt, Prämien, Arzt- oder Spitalrechnungen, Leistungen, Versicherungsmodelle)?\n\n"
              f"Nachricht: {question[:500]}"}],
            temperature=0, max_tokens=3, model=settings.guard_model,
        )
    except Exception:
        return False
    return _fold(reply).strip().startswith(("ja", "yes", "oui", "si"))


def check(question: str, has_document: bool = False) -> str:
    """'ok' | 'off_topic' | 'injection' | 'medical'."""
    q = _fold(question)
    if INJECTION.search(q):
        return "injection"
    if MEDICAL.search(q):
        return "medical"
    if has_document or DOMAIN.search(q):
        return "ok"
    if settings.llm_configured and _ask_model(question):
        return "ok"
    return "off_topic"


def document_in_scope(text: str) -> bool:
    """A document must look like insurance or health-cost material (bill, policy, letter)."""
    return len(DOMAIN.findall(_fold(text))) >= 3
