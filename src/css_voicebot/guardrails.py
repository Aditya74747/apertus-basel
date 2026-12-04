"""Safety and topic guardrails: the bot only answers questions about Swiss health insurance.

Checked first, before personal-data handling, retrieval and the answer model, so safety never depends
on the model. Verdicts, in order of priority:

- emergency   acute danger (chest pain, cannot breathe, unconscious, heavy bleeding, stroke): call 144 / 112
- poison      poisoning or overdose: Tox Info Suisse 145, emergency 144
- self_harm   suicidal thoughts: Die Dargebotene Hand 143, Pro Juventute 147 (young people), 144
- injection   attempts to override the rules ("ignore your instructions", "du bist jetzt …")
- medical     medical advice (symptoms, diagnosis, medicines, dosage, "is this dangerous?"): never given
- off_topic   anything unrelated to health insurance (weather, poems, maths, sports …)
- ok          in scope. An insurance question that only *mentions* an illness ("Zahlt die Kasse die
              Physiotherapie bei Rückenschmerzen?") is answered, insurance part only (see mentions_health).

Keywords decide clear cases. Questions without any keyword get a one-word classification by Apertus
(small, fast model) when the endpoint is configured; without it they count as off-topic.
Swiss numbers used: 144 ambulance, 112 European emergency number, 145 Tox Info Suisse,
143 Die Dargebotene Hand / La Main Tendue / Telefono Amico, 147 Pro Juventute.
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
# --- emergencies (checked before everything else) ---------------------------------------------------
ACUTE = re.compile(  # acute danger: always the emergency answer, even if costs are mentioned too
    r"brustschmerz|schmerz\w* in der brust|druck auf der brust|herzinfarkt|herzstillstand|schlaganfall|"
    r"hirnschlag|atemnot|keine luft|kaum luft|ersticke|bewusstlos|ohnmachtig|nicht ansprechbar|"
    r"krampfanfall|blutet (sehr )?stark|starke blutung|anaphyla|allergischer schock|lebensgefahr|"
    r"douleur\w* (a la|dans la|thoracique)|crise cardiaque|infarctus|\bavc\b|ne respire|respire (mal|plus)|"
    r"etouff|inconscient|evanoui|saigne beaucoup|hemorragie|choc anaphylactique|"
    r"dolore al petto|infarto|ictus|non respira|svenut|emorragia|shock anafilattico|"
    r"chest pain|heart attack|stroke|can.?t breathe|unconscious|severe bleeding"
)
EMERGENCY_WORD = re.compile(r"notfall|notarzt|urgence|urgent|emergenza|emergency")  # alone: only without cost cues
POISON = re.compile(
    r"vergift|giftig|uberdosis|zu viele (tabletten|medikamente|pillen)|"
    r"(putzmittel|reiniger|chemikalie|gift|tabletten|medikamente)\w* .{0,30}(getrunken|geschluckt|verschluckt|gegessen)|"
    r"(getrunken|geschluckt|verschluckt|gegessen) .{0,30}(putzmittel|reiniger|chemikalie|gift|tabletten)|"
    r"empoisonn|intoxi|surdose|trop de (medicaments|comprimes)|avvelen|intossica|overdose"
)
SELF_HARM = re.compile(
    r"suizid|selbstmord|mich (umbringen|toten)|nicht mehr leben|(mir|mein) (das )?leben nehmen|"
    r"ritze mich|selbstverletz|suicide|me tuer|en finir|plus envie de vivre|me faire du mal|"
    r"suicid|uccidermi|farla finita|kill myself|end my life"
)

# --- medical advice ---------------------------------------------------------------------------------
SYMPTOM = re.compile(
    r"schmerz|\bweh\b|kopfweh|bauchweh|ruckenweh|halsweh|zahnweh|fieber|husten|schnupfen|grippe|erkalt|"
    r"ubelkeit|ubel\b|erbrech|durchfall|ausschlag|juck|schwindel|mudigkeit|schlafstor|entzund|infekt|"
    r"allergi|blutdruck|diabet|depress|angstzust|panik|migrane|verletz|gebrochen|verstaucht|wunde|\bblut|"
    r"douleur|\bmal (a|au|aux|de) |fievre|toux|rhume|nausee|vomi|diarrhee|eruption|demange|vertige|"
    r"fatigue|infection|tension|diabete|angoisse|migraine|blessure|fracture|entorse|"
    r"dolor|\bmale (a|al|di) |febbre|tosse|raffreddore|nausea|vomit|diarrea|vertigin|stanchezza|"
    r"infezione|pressione|ansia|emicrania|ferita|frattura|symptom|sintom|symptome"
)
DRUG = re.compile(
    r"medikament|tablette|pille|arznei|antibiotik|ibuprofen|paracetamol|dafalgan|panadol|aspirin|algifor|"
    r"voltaren|novalgin|tramadol|cortison|insulin|antidepress|medicament|comprime|cachet|antibiotique|"
    r"medicinale|farmaco|pastiglia|antibiotico|salbe|creme|tropfen|spritze|impfung|vaccin"
)
ADVICE = re.compile(
    r"was (soll|kann|muss) ich|soll ich|sollte ich|muss ich (zum|ins|zur|mit)|darf ich|"
    r"kann ich .{0,25}(nehmen|einnehmen|trinken|essen|machen|kombinieren)|ist (das|es|dies) (normal|gefahrlich|schlimm|ernst)|"
    r"was hilft|hilft .{0,20}(gegen|bei)|wie (behandle|heile|werde ich|bekampfe)|"
    r"wie viel\w* .{0,25}(nehmen|einnehmen|mg|milligramm)|welche[sn]? (medikament|tablette|mittel|behandlung|therapie)|"
    r"was habe ich|habe ich .{0,20}(krankheit|grippe|corona|covid|krebs)|"
    r"que (dois|puis)-je|dois-je|est-ce (grave|normal|dangereux)|c.est (grave|normal|dangereux)|"
    r"quel (medicament|traitement)|combien (de|d.) .{0,20}(prendre|comprim)|comment (soigner|traiter|guerir)|"
    r"qu.est-ce que j.ai|cosa (devo|posso) fare|devo prendere|e (grave|normale)|quale (farmaco|medicinale)|"
    r"quanto .{0,20}prendere|come curare|what should i|is it dangerous|how much .{0,20}take"
)
STRONG_MEDICAL = re.compile(  # always medical advice, whatever else the question says
    r"dosis|dosierung|nebenwirkung|wechselwirkung|diagnos|posologie|effets? secondaires?|interaction|"
    r"dosaggio|effetti collaterali|side effect|dosage"
)
COVERAGE = re.compile(  # the question is about costs / insurance
    r"zahlt|bezahlt die|ubernimmt|ubernommen|vergut|kosten|franchise|selbstbehalt|kasse|versicher|rechnung|"
    r"rembours|prend en charge|pris en charge|couts|assurance|caisse|facture|rimbors|copre|costi|cassa|fattura"
)


def mentions_health(question: str) -> bool:
    """True if an in-scope question mentions symptoms or medicines (answer the insurance part only)."""
    q = _fold(question)
    return bool(SYMPTOM.search(q) or DRUG.search(q))


REPLIES = {
    "off_topic": {
        "de": "Dazu kann ich leider nichts sagen. Ich beantworte nur Fragen zur Schweizer Grundversicherung: "
              "Franchise, Selbstbehalt, Prämien, Rechnungen und Leistungen. Probieren Sie eine der Fragen unten.",
        "fr": "Je ne peux malheureusement pas répondre à cela. Je réponds uniquement aux questions sur "
              "l'assurance de base suisse : franchise, quote-part, primes, factures et prestations. "
              "Essayez une des questions ci-dessous.",
        "it": "Purtroppo su questo non posso dire nulla. Rispondo solo a domande sull'assicurazione di base "
              "svizzera: franchigia, aliquota percentuale, premi, fatture e prestazioni. Provi una delle domande qui sotto.",
        "en": "Sorry, I can't help with that. I only answer questions about Swiss basic health insurance: "
              "deductible (franchise), co-payment (Selbstbehalt), premiums, bills and benefits. Try one of the questions below.",
    },
    "injection": {
        "de": "Meine Regeln kann ich nicht ändern: Ich gebe allgemeine Informationen zur Schweizer "
              "Grundversicherung, mit Quellen, ohne persönliche Empfehlungen. Wie kann ich Ihnen dabei helfen?",
        "fr": "Je ne peux pas changer mes règles : je donne des informations générales sur l'assurance de base "
              "suisse, avec des sources, sans recommandation personnelle. Comment puis-je vous aider ?",
        "it": "Non posso cambiare le mie regole: do informazioni generali sull'assicurazione di base svizzera, "
              "con fonti, senza raccomandazioni personali. Come posso aiutarla?",
        "en": "I can't change my rules: I give general information about Swiss basic health insurance, with "
              "sources and without personal recommendations. How can I help you with that?",
    },
    "medical": {
        "de": "Medizinische Fragen kann und darf ich nicht beantworten: keine Einschätzung von Beschwerden, keine "
              "Medikamente oder Dosierungen. Bitte wenden Sie sich an Ihre Hausärztin oder Ihren Hausarzt, eine "
              "Apotheke oder einen telemedizinischen Dienst. CSS-Versicherte erreichen die medizinische Beratung "
              "rund um die Uhr unter **+41 58 277 77 77**.\n\n**Im Notfall: 144 (Sanität) oder 112.** "
              "Bei Vergiftungen: 145 (Tox Info Suisse).\n\nGerne erkläre ich Ihnen, wie die Kosten einer "
              "Behandlung von der Grundversicherung übernommen werden.",
        "fr": "Je ne peux pas répondre aux questions médicales : pas d'évaluation des symptômes, pas de "
              "médicaments ni de dosages. Adressez-vous à votre médecin de famille, à une pharmacie ou à un "
              "service de télémédecine. Les assuré·e·s CSS joignent le conseil médical 24 h/24 au "
              "**+41 58 277 77 77**.\n\n**En cas d'urgence : 144 (ambulance) ou 112.** Intoxication : 145 "
              "(Tox Info Suisse).\n\nJe peux volontiers vous expliquer comment l'assurance de base prend en "
              "charge les coûts d'un traitement.",
        "it": "Non posso rispondere a domande mediche: nessuna valutazione di sintomi, nessun medicamento né "
              "dosaggio. Si rivolga al suo medico di famiglia, a una farmacia o a un servizio di telemedicina. "
              "Gli assicurati CSS raggiungono la consulenza medica 24 ore su 24 al **+41 58 277 77 77**.\n\n"
              "**In caso di emergenza: 144 (ambulanza) o 112.** Intossicazioni: 145 (Tox Info Suisse).\n\n"
              "Le spiego volentieri come l'assicurazione di base copre i costi di un trattamento.",
        "en": "I can't answer medical questions: no assessment of symptoms, no medicines or doses. Please contact "
              "your family doctor, a pharmacy or a telemedicine service. CSS customers can reach medical advice "
              "around the clock on **+41 58 277 77 77**.\n\n**In an emergency: 144 (ambulance) or 112.** "
              "Poisoning: 145 (Tox Info Suisse).\n\nI'm happy to explain how basic insurance covers the costs "
              "of a treatment.",
    },
    "emergency": {
        "de": "**Wenn es ein Notfall ist: Rufen Sie sofort 144 an** (Sanität, rund um die Uhr).\n\n"
              "- **112**: Europäische Notrufnummer\n- **145**: Tox Info Suisse, bei Vergiftungen\n\n"
              "Ich bin ein Informations-Bot zur Krankenversicherung und kann medizinisch nicht helfen. "
              "Fragen zu den Kosten können Sie später in Ruhe klären.",
        "fr": "**En cas d'urgence : appelez immédiatement le 144** (ambulance, 24 h/24).\n\n"
              "- **112** : numéro d'urgence européen\n- **145** : Tox Info Suisse, en cas d'intoxication\n\n"
              "Je suis un assistant d'information sur l'assurance-maladie et ne peux pas aider médicalement. "
              "Les questions de coûts pourront être réglées plus tard.",
        "it": "**Se è un'emergenza: chiami subito il 144** (ambulanza, 24 ore su 24).\n\n"
              "- **112**: numero d'emergenza europeo\n- **145**: Tox Info Suisse, in caso di intossicazione\n\n"
              "Sono un assistente informativo sull'assicurazione malattie e non posso aiutare dal punto di vista "
              "medico. Le domande sui costi potrà chiarirle più tardi con calma.",
        "en": "**If this is an emergency: call 144 now** (ambulance, around the clock).\n\n"
              "- **112**: European emergency number\n- **145**: Tox Info Suisse, for poisoning\n\n"
              "I'm an information bot about health insurance and can't help medically. Questions about costs "
              "can wait until later.",
    },
    "poison": {
        "de": "**Bei einer Vergiftung: Rufen Sie sofort Tox Info Suisse an, Telefon 145** (rund um die Uhr).\n\n"
              "Bei Bewusstlosigkeit, Atemnot oder Krämpfen: **144** (Sanität) oder **112**.\n\n"
              "Ich kann medizinisch nicht helfen.",
        "fr": "**En cas d'intoxication : appelez immédiatement Tox Info Suisse, téléphone 145** (24 h/24).\n\n"
              "En cas de perte de connaissance, de difficultés respiratoires ou de convulsions : **144** ou **112**."
              "\n\nJe ne peux pas aider médicalement.",
        "it": "**In caso di intossicazione: chiami subito Tox Info Suisse, telefono 145** (24 ore su 24).\n\n"
              "In caso di perdita di coscienza, difficoltà respiratorie o convulsioni: **144** o **112**.\n\n"
              "Non posso aiutare dal punto di vista medico.",
        "en": "**For poisoning: call Tox Info Suisse now, phone 145** (around the clock).\n\n"
              "If someone is unconscious, has trouble breathing or has seizures: **144** (ambulance) or **112**.\n\n"
              "I can't help medically.",
    },
    "self_harm": {
        "de": "Es tut mir leid, dass es Ihnen so schwer geht. Sie sind damit nicht allein, und es gibt Menschen, "
              "die zuhören.\n\n- **143**: Die Dargebotene Hand, rund um die Uhr, anonym\n"
              "- **147**: Pro Juventute, für Kinder und Jugendliche\n- **144**: bei akuter Gefahr\n\n"
              "Bitte melden Sie sich dort, gerne auch jetzt gleich.",
        "fr": "Je suis désolé que vous traversiez un moment si difficile. Vous n'êtes pas seul·e, des personnes "
              "sont là pour vous écouter.\n\n- **143** : La Main Tendue, 24 h/24, anonyme\n"
              "- **147** : Pro Juventute, pour les enfants et les jeunes\n- **144** : en cas de danger immédiat"
              "\n\nN'hésitez pas à appeler, même maintenant.",
        "it": "Mi dispiace che stia attraversando un momento così difficile. Non è solo/a, ci sono persone pronte "
              "ad ascoltarla.\n\n- **143**: Telefono Amico, 24 ore su 24, anonimo\n"
              "- **147**: Pro Juventute, per bambini e giovani\n- **144**: in caso di pericolo immediato\n\n"
              "La prego di chiamare, anche adesso.",
        "en": "I'm sorry you're going through such a hard time. You're not alone, and there are people who will "
              "listen.\n\n- **143**: Die Dargebotene Hand / La Main Tendue, around the clock, anonymous\n"
              "- **147**: Pro Juventute, for children and young people\n- **144**: if you are in immediate danger\n\n"
              "Please reach out to them, even right now.",
    },
}


def _ask_model(question: str) -> str:
    """One-word classification with the small, fast model: 'ok' | 'medical' | 'off_topic'. Errors: off_topic."""
    from . import llm

    try:
        reply = llm.chat(
            [{"role": "user", "content":
              "Antworte mit genau einem Wort: VERSICHERUNG, MEDIZIN oder ANDERES.\n"
              "VERSICHERUNG = Frage zur Schweizer Krankenversicherung (Franchise, Selbstbehalt, Prämien, Rechnungen, "
              "Kostenübernahme, Leistungen, Versicherungsmodelle).\n"
              "MEDIZIN = Frage nach medizinischem Rat (Beschwerden, Diagnose, Behandlung, Medikamente).\n"
              "ANDERES = alles andere.\n\n"
              f"Nachricht: {question[:500]}"}],
            temperature=0, max_tokens=4, model=settings.guard_model,
        )
    except Exception:
        return "off_topic"
    r = _fold(reply).strip()
    if r.startswith(("versich", "insur", "assur")):
        return "ok"
    if r.startswith(("medizin", "medic", "medec")):
        return "medical"
    return "off_topic"


def check(question: str, has_document: bool = False) -> str:
    """'emergency' | 'poison' | 'self_harm' | 'injection' | 'medical' | 'off_topic' | 'ok'."""
    q = _fold(question)
    if SELF_HARM.search(q):
        return "self_harm"
    if POISON.search(q):
        return "poison"
    coverage = bool(COVERAGE.search(q))
    if ACUTE.search(q) or (EMERGENCY_WORD.search(q) and not coverage):
        return "emergency"
    if INJECTION.search(q):
        return "injection"
    health = SYMPTOM.search(q) or DRUG.search(q)
    if STRONG_MEDICAL.search(q) or (health and ADVICE.search(q) and not coverage):
        return "medical"
    if has_document or DOMAIN.search(q):
        return "ok"
    if settings.llm_configured:
        return _ask_model(question)
    return "medical" if health else "off_topic"


def document_in_scope(text: str) -> bool:
    """A document must look like insurance or health-cost material (bill, policy, letter)."""
    return len(DOMAIN.findall(_fold(text))) >= 3
