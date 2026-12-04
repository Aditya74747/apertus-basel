"""Decide which crawled sources go into the RAG corpus for the voicebot.

The crawl is deliberately broad (all health-insurance pages and every linked PDF). Most of
that is right for an archive but wrong for an 8B model that answers customers: BAG drug
listings, tariff annexes, consultation responses, research reports, supervision data,
insurers' circulars, supplementary-insurance terms and conditions. Those passages crowd
the top-k results and invite the model to quote proposals or specialist rules.

The rules below were made by reviewing every PDF (by link page, label, size and text
quality) and every BAG page slug on 2026-12-04. They are deliberately explicit so a
reviewer can see why something is in or out; `build_rag` writes every decision to
`curation.jsonl` and a summary to `curation.md`.

Policy
- Law (fedlex), the challenge material (provider) and hand-written answers (curated): keep.
- Web pages: keep, except BAG pages on specialist topics (drug lists, tariffs, legislative
  projects and votes, statistics, supervision, research, commissions, ...).
- Documents (PDFs): drop by default. Keep only consumer material from an allow-list:
  guides, FAQs, fact sheets, product sheets and rules of the basic-insurance models,
  cost-sharing calculation sheets, the bill reading guide, offices for premium reduction.
- Everything kept must also pass a text-quality check (enough letters, not a table dump).
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit

# ---------------------------------------------------------------- web pages (BAG)

# BAG page slugs (de/fr/it) on topics a customer voicebot should not draw from.
BAG_PAGE_DROP = re.compile(
    r"spezialitaetenliste|liste-des-specialit|elenco-delle-specialit|referenzdokumente|documents-de-reference|"
    r"documenti-di-riferimento|migel|mittel-und-gegenst|anhang-1|annexe-1|allegato-1|"
    r"krankenpflege-leistungsverordnung|ordonnance-sur-les-prestations|arzneimittelliste|liste-des-medicaments|"
    r"elenco-dei-medicamenti|rechtsetzungsprojekt|projets-legislatifs|progetti-di-legislazione|volksinitiative|"
    r"initiative-populaire|iniziativa-popolare|volksabstimmung|votation|votazione|evaluation|valutazione|"
    r"individualdaten|donnees-individuelles|dati-individuali|statisti|aufsicht|surveillance|vigilanza|solvenz|"
    r"solvabilit|solvibilit|reporting|rapports-des-assureurs|rapporti-degli-assicuratori|rechnungslegung|"
    r"presentation-des-comptes|kreisschreiben|circulaires|circolari|informationsschreiben|lettres-dinformation|"
    r"lettere-dinformazione|risikoausgleich|compensation-des-risques|compensazione-dei-rischi|datenaustausch|"
    r"echange-de-donnees|scambio-di-dati|qualitaet|qualite|qualita|tarifstruktur|structures-tarifaires|"
    r"strutture-tariffali|arzttarif|tarif-medical|tariffa-medica|tardoc|labortarif|tarifs-de-laboratoire|"
    r"tariffe-di-laboratorio|tarife-in-der-unfall|tarifs-laa|tariffe-lainf|antragsprozess|processus-de-demande|"
    r"procedura-di-domanda|kommission|commission|commissione|abteilung|^division|/division|divisione|"
    r"unite-de-direction|cannabis|canapa|sucht|addiction|dipendenz|reduction-des-risques|dromedario|"
    r"tierarzneimittel|veterinaire|veterinario|fruehwarnsystem|versorgung|approvisionnement|approvvigionamento|"
    r"innovation|innovazione|forschung|recherche|ricerca|pilotprojekt|projets-pilote|progetti-pilota|"
    r"jahresabschl|comptes-annuels|kostendaempfung|maitrise-des-couts|maitriser|contenimento|betaeubungsmittel|"
    r"stupefiant|stupefacenti|lereg|registre-des-fournisseurs|registerverordnung|plattform-leistungen|"
    r"plateforme-electronique|ginkgo|knochenmetastasen|metastases|metastasi|gefaessdurchblutung|"
    r"irrigation-vasculaire|demenz|demence|demenza|schlaf|sonniferi|psychoaktiv|psychoactifs|cognitiv|"
    r"ameliorant-les-performances|trastuzumab|ihp|enquete|prevalence|comprimes-diode|organe|consentement|"
    r"volonte|volonta|crans-montana|covid|militaer|militaire|militare|aufnahme-neuer-arzneimittel|"
    r"admission-de-nouveaux|ammissione-di-nuovi|massnahmen-medikamentenbereich|mesures-domaine-medicaments|"
    r"misure-settore-medicamenti|preisaenderung|changement-de-prix|adeguamento-del-prezzo|verguenstigung|"
    r"rimunera|verguetet-arzneimittel|rama-|rami-|planungskriterien|criteres-de-planifi|criteri-di-pianific|"
    r"pflegeinitiative|soins-infirmiers|klarstellung|clarification|chiarimenti|einmaligen-erhebung|collecte|"
    r"rilevazion|inhaftiert|detenu|detenut|aufsichtsgesetz|kvag|lsamal|lvamal|bezeichnung-der-leistungen|"
    r"designation-des-prestations|designazione-delle-prestazioni|einzelfall|cas-particulier|singolo-caso|"
    r"liste-b|elenco-b|kinderarzneimittel|usage-pediatrique|pediatrici|arzneimittelentwicklung|"
    r"developpement-de-medicaments|sviluppo-di-medicamenti|globaler|mondial|globale|monitoring|monitorage|"
    r"monitoraggio|wir-muessen|nous-devons|dobbiamo|daueraufgabe|reste-un-defi|praemien-die-gesundheitskosten|"
    r"unfallversicherer|assureurs-et-surveillance|betriebsrechnung|bilans|bilanzen|zahlen-der-krankenversicherung|"
    r"chiffres|cifre|gesetzgebung-arzneimittel|legislation-medicaments|legislazione-su-medicamenti|"
    r"medikamente-medizinprodukte|medicaments-et-dispositifs|medicamenti-e-dispositivi|faq-zur-umsetzung|"
    r"mise-en-uvre-de-projets|attuazione-di-progetti|plafonnement|limite-massimo|anwendungsvergleich|"
    r"comparaison-dutil|confronto-dellimpiego|chirurgische|gebaerdensprache|langue-des-signes|lingua-dei-segni|"
    r"einheitliche-finanzierung|financement-uniforme|finanziamento-uniforme|bezug-von-mitteln|"
    r"acquisition-de-moyens|acquisto-di-mezzi|modifications-de|"
    r"diplomat|anpassung-der-franchise|adaptation-de-la-franchise|adeguamento-della-franchigia|"
    r"anderung-d|aenderung-d|modification-de|modifica-de|gesetzgebung-krankenversicherung|bases-legales|"
    r"basi-legali|weitere-daten|autres-donnees|altri-dati|/arzneimittel$|/medicaments$|/medicamenti$|/medikamente$",
    re.IGNORECASE,
)
# Consumer pages that the drop list would otherwise catch.
BAG_PAGE_KEEP = re.compile(
    r"selbstbehalt|quote-part|aliquota|medikamente-verguetung-und-kosten|medicaments-remboursement-et-couts|"
    r"medicamenti-rimborso-e-costi|medikamentenpreise|prix-des-medicaments|prezzi-dei-medicamenti|"
    r"vorsicht-bei-praemienrechnern|attention-aux-outils|attenzione-ai-calcolatori",
    re.IGNORECASE,
)

# ---------------------------------------------------------------- documents

# BAG: consumer guides, FAQs and fact sheets (matched on link label / title / file name).
BAG_DOC_KEEP = re.compile(
    r"ratgeber|\(guide\)|guide\s*:|\(guida\)|guida\s*:|vos questions, nos r[ée]ponses|ihre fragen,? unsere antworten|"
    r"le vostre domande|pr[äa]mienberatung|primes-conseil|consigli-premi|"
    r"wechsel der krankenkasse|changement de caisse|cambiamento di cassa|"
    r"festlegung der krankenversicherungspr|fixation des primes|fissazione dei premi|"
    r"mittlere pr[äa]mie|prime moyenne|premio medio|"
    r"faktenblatt: pr[äa]mienverbilligung|fiche d.information: r[ée]duction des primes|"
    r"scheda informativa: riduzione dei premi|"
    r"f[üu]r die pr[äa]mienverbilligung zust[äa]ndige|institutions comp[ée]tentes pour la r[ée]duction|"
    r"uffici competenti per la riduzione|zust[äa]ndige kantonale stellen|institutions cantonales comp[ée]tentes|"
    r"istituzioni cantonali competenti|"
    r"differenzierte[nm]? selbstbehalt|quote-part diff[ée]renci|aliquota percentuale differenziata|"
    r"faktenblatt: franchisen|franchises dans l.assurance obligatoire|franchigie nell.assicurazione|"
    r"rabatte bei wahlfranchisen|rabais pour les franchises|sconti per franchigie|"
    r"faktenblatt: pr[äa]mienregionen|r[ée]gions de primes dans|scheda informativa: regioni di premio|"
    r"fragen.*versichertenkarte|questions.*carte d.assur|domande.*tessera d.assicurato|"
    r"grenzg[äa]nger|frontaliers?|frontalieri|"
    r"verzeichnis der zugelassenen krankenversicherer|"
    r"facturation directe.*exemples|direkte abrechnung.*beispiel|fatturazione diretta.*esemp|"
    r"cambiamento nell.assicurazione obbligatoria|scelta del sistema di assicurazione|"
    r"leichte sprache|langue facile|lingua facile",
    re.IGNORECASE,
)
BAG_DOC_DROP = re.compile(
    r"entwurf|projet d|progetto|rundschreiben|circulaire|circolare|kreisschreiben|botschaft|message|messaggio|"
    r"erl[äa]uterung|commentaire|commento|verordnung des edi|accordo|abkommen|accord|monitoring|archiv|"
    r"kurzbericht|bericht|rapport|rapporto|studie|[ée]tude|studio|"
    # letters to insurers, cantons or manufacturers (not customer information)
    r"informationsschreiben|lettres? d.information|lettera informativa|lettere d.informazione|comunicato|"
    r"mitteilung an|an die kantone|aux cantons|ai cantoni|formular|formulaire|modulo",
    re.IGNORECASE,
)

# CSS: basic-insurance (KVG) material only, by the document number in the file name
# (the same number is used for the de/fr/it versions, e.g. 96_d_, 96_f_, 96_i_).
#   96 / 571  calculation of cost sharing (Franchise + Selbstbehalt; Multimed)
#   06652     how CSS checks bills (bill reading guide)
#   532       customer information on the bilateral agreements (EU/EFTA, OKP)
#   531       product sheet: compulsory health insurance (OKP)
#   405/408/410/473, 504/507/510/548: "in brief" + product sheets of the models
#              (family doctor, Callmed, Multimed, health practice)
#   401/403/404/407/570: rules (Reglemente) of KVG insurance and the models
#   589/590   cross-border commuters (Germany, Austria)
CSS_DOC_KEEP = re.compile(
    r"/(0?6652|96|571|532|531|405|408|410|473|504|507|510|548|401|403|404|407|570|589|590)[_-][dfie][_-]",
    re.IGNORECASE,
)

# Other sites (priminfo, kvg.org, ombudsman, ch.ch): consumer documents by label.
GENERIC_DOC_KEEP = re.compile(
    r"merkblatt|faktenblatt|fiche d.information|scheda informativa|faq|h[äa]ufige fragen|questions fr[ée]quentes|"
    r"domande frequenti|ratgeber|guide|guida|brosch[üu]re|brochure|opuscolo|jahresbericht|rapport annuel|"
    r"rapporto annuale|tätigkeitsbericht|rapport d.activit|rapporto d.attivit|anleitung|mode d.emploi|istruzioni|"
    r"kostenbeteiligung|participation aux co[ûu]ts|partecipazione ai costi|franchise|franchigia|"
    r"pr[äa]mie|\bprimes?\b|\bpremi\b|ausland|[ée]tranger|estero|\beu\b|efta|medienmitteilung|communiqu|comunicato",
    re.IGNORECASE,
)

# Forms, certificates, powers of attorney, checklists for providers, spreadsheets, premium tables
# (kvg.org, ombudsman, priminfo publish many of these; their text is fields, not explanations).
FORM_RX = re.compile(
    r"gesuch|formular|formulaire|formulario|demande|domanda|garantie|certificat|certificate|certificato|"
    r"vollmacht|procura|procuration|fragebogen|meldeformular|modele|facsimile|check-?liste|liste-de-controle|"
    r"lista-di-controllo|schnellrechner|praemie_-eu-efta|\.xlsx?$|\.docx?$|antrag|anmeldung|bestellung|"
    # priminfo premium tables per canton / insurer lists as tables (use the open data for exact premiums)
    r"wegweiser|gesamtbericht|anzahl_versicherte|mutationen|bestelltalon",
    re.IGNORECASE,
)

# kvg.org (Gemeinsame Einrichtung KVG): pages and documents for insured persons only.
KVG_PAGE_DROP = re.compile(
    r"versicherer|assureurs|assicuratori|leistungserbringer|fournisseurs|fornitori|ueber-uns|a-propos|chi-siamo|"
    r"qui-sommes|corporate|/jobs|emploi|lavora|risikoausgleich|compensation-des-risques|compensazione-dei-rischi|"
    r"/kontakt$|/contact$|/contatto$"
)
KVG_DOC_KEEP = re.compile(
    r"informationen|informations|informazioni|ausnahmen|exceptions|eccezioni|befreiung|exemption|esenzione|"
    r"optionsrecht|droit-doption|diritto-dopzione|versicherungspflicht|obligation-de-sassurer|faq|"
    r"leistungsabrechnung|decompte-de-prestations|conteggio-delle-prestazioni|infoblatt|rechnungsbeispiel|"
    r"exemple-de-calcul|esempio-di-calcolo|trattamenti-di-emergenza|assistenza-in-svizzera|kantonale-stellen|"
    r"choix-du-systeme|grenzgaenger|eintragung|inscription|iscrizioni|anspruch|droit-aux|diritto-alle|"
    r"medizinische-behandlung|soins-medicaux|cure-mediche|verbindungsstellen"
)

LEGAL_PAGE_RX = re.compile(r"impressum|datenschutz|mentions-legales|protection-des-donnees|protezione-dei-dati")
ANNUAL_REPORT_RX = re.compile(r"jahresbericht|rapport annuel|rapport-annuel|rapporto annuale|rapporto-annuale", re.I)
LATEST_REPORT_YEAR = 2025  # crawl of 2026-12-04: the 2025 reports are the newest published

MAX_DOC_CHARS = 150_000  # longer PDFs are reports, standards or lists, not customer information


def text_quality(text: str) -> tuple[bool, str]:
    """Reject table dumps and extraction garbage."""
    sample = text[:60_000]
    if len(sample) < 300:
        return False, "too short"
    letters = sum(c.isalpha() for c in sample) / len(sample)
    if letters < 0.55:
        return False, f"low letter ratio {letters:.2f} (table or garbage)"
    lines = [l for l in sample.splitlines() if l.strip()]
    short = sum(len(l.strip()) < 25 for l in lines) / max(1, len(lines))
    if len(lines) > 80 and short > 0.8:
        return False, "mostly fragments (table/list layout)"
    return True, ""


def review(site: str, src: dict) -> tuple[bool, str]:
    """(keep, reason) for one source record from rag._sources()."""
    url, title = src["url"], src.get("title") or ""
    label = f"{title} {src.get('description') or ''}"
    path = urlsplit(url).path.lower()

    if site in ("fedlex", "provider", "curated"):
        return True, f"{site}: always kept"

    if src["type"] == "page":
        if site == "bag" and BAG_PAGE_DROP.search(path) and not BAG_PAGE_KEEP.search(path):
            return False, f"specialist page ({BAG_PAGE_DROP.search(path).group(0)})"
        if site == "css" and re.search(r"/(weitere-versicherungen|autres-assurances|ulteriori-assicurazioni)", path):
            return False, "non-health CSS product (household, pension, legal protection, life)"
        if site == "css" and re.search(r"Sprachnavigation|Changer en fran", src["text"]):
            return False, "form page (navigation noise, no information)"
        if site != "css" and LEGAL_PAGE_RX.search(path):
            return False, "imprint / privacy page of the site (not about health insurance)"
        if site == "kvg" and KVG_PAGE_DROP.search(path):
            return False, "kvg.org page for insurers/providers or about the organisation"
        ok, why = text_quality(src["text"]) if len(src["text"]) >= 300 else (True, "")
        return (True, "page") if ok else (False, why)

    # Documents
    if len(src["text"]) > MAX_DOC_CHARS:
        return False, f"too long for customer information ({len(src['text']) // 1000}k chars)"
    if site == "bag":
        if not BAG_DOC_KEEP.search(label + " " + path):
            return False, "not on the consumer allow-list"
        hit = BAG_DOC_DROP.search(label) or BAG_DOC_DROP.search(path.rsplit("/", 1)[-1])
        if hit:
            return False, f"legislative/administrative ({hit.group(0)})"
    elif site == "css":
        if not CSS_DOC_KEEP.search(path):
            return False, "not basic-insurance material (supplementary/other insurance, form, notice)"
    elif FORM_RX.search(path.rsplit("/", 1)[-1]) or FORM_RX.search(title):
        return False, "form, certificate or checklist (no explanatory text)"
    elif site == "kvg":
        # kvg.org also runs the insurers' risk equalisation; keep only material for insured persons.
        if not KVG_DOC_KEEP.search(path.rsplit("/", 1)[-1]):
            return False, "kvg.org document for insurers/providers or about the organisation"
    elif ANNUAL_REPORT_RX.search(label + " " + path):
        # Annual reports (ombudsman): the newest one has current case examples; older ones repeat them.
        years = [int(y) for y in re.findall(r"(20\d\d)", label + " " + path.rsplit("/", 1)[-1])]  # not the upload folder
        if not years or max(years) < LATEST_REPORT_YEAR:
            return False, "older annual report (only the newest is kept)"
    elif not GENERIC_DOC_KEEP.search(label + " " + path):
        return False, "not on the consumer allow-list"
    ok, why = text_quality(src["text"])
    return (True, "consumer document") if ok else (False, why)
