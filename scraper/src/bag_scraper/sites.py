"""Site profiles: everything that differs between the websites we scrape.

Each profile says where a site lives, how its URLs carry the language, which
sections are relevant for a health-insurance voicebot, and how to find the main
content of a page. `bag-scraper crawl --site <key>` uses these defaults; every
value can still be overridden on the command line.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# URL-path filters for health insurance topics in DE/FR/IT/EN.
HEALTH_INSURANCE = [
    r"krankenversicherung", r"assurance-maladie", r"assicurazione-malattie",
    r"health-insurance", r"praemie", r"primes?", r"premi", r"premium",
    r"kvg", r"lamal", r"okp", r"tarif", r"tardoc", r"pauschal", r"forfait",
    r"arzneimittel", r"medikament", r"medicament", r"medicinal", r"spezialitaetenliste",
    r"migel", r"leistung", r"prestation", r"franchise", r"kostenbeteiligung",
    r"verbilligung", r"reduction", r"versicherer", r"assureur",
]


@dataclass(frozen=True)
class SiteProfile:
    key: str
    name: str  # human-readable publisher, used for source references
    base_url: str
    kind: str  # "authority" (federal/public body), "insurer", "ombudsman"
    description: str
    languages: tuple[str, ...] = ("de", "fr", "it", "en")
    # Language of pages whose path has no /de/, /fr/... prefix (None = skip such pages).
    default_lang: str | None = None
    include: tuple[str, ...] = ()
    exclude: tuple[str, ...] = ()
    seeds: tuple[str, ...] = ()
    follow_depth: int = 0
    use_sitemap: bool = True
    # Extra CSS selectors: tried before the generic main-content selectors / removed as noise.
    main_selectors: tuple[str, ...] = ()
    noise_selectors: tuple[str, ...] = ()
    notes: str = ""
    extra: dict = field(default_factory=dict)


SITES: dict[str, SiteProfile] = {
    p.key: p
    for p in [
        SiteProfile(
            key="bag",
            name="Bundesamt für Gesundheit (BAG)",
            base_url="https://www.bag.admin.ch",
            kind="authority",
            description="Federal Office of Public Health: KVG/LAMal, premiums, benefits, tariffs, medicines.",
            include=tuple(HEALTH_INSURANCE),
        ),
        SiteProfile(
            key="css",
            name="CSS Versicherung",
            base_url="https://www.css.ch",
            kind="insurer",
            description=(
                "CSS public pages: basic insurance, insurance models (Hausarzt, HMO, Telmed, Multimed), "
                "deductibles, cost sharing, bills, premium reductions, hospital stays."
            ),
            include=(
                # DE / FR / IT / EN path segments of the relevant sections.
                r"/privatkunden/richtig-versichert/", r"/clients-prives/bien-assure/",
                r"/clienti-privati/ben-assicurati/", r"/private-customers/properly-insured/",
                r"/privatkunden/schnell-erledigt/(selber-erledigen|hilfe-erhalten)/",
                r"/clients-prives/vite-regle/(faire-soi-meme|demander-aide)",
                r"/clienti-privati/presto-fatto/(fallo-da-solo|richiedere-aiuto)",
                r"/private-customers/quick-easy/(do-it-yourself|get-help)",
                # Doctor / hospital advice (hospital stays, family doctor search, second opinion).
                r"/privatkunden/meine-gesundheit/beratung/arzt-spital",
                r"/clients-prives/ma-sante/conseil/medecin-hopital",
                r"/clienti-privati/mia-salute/consulenza/medico-ospedale",
                r"/private-customers/my-health/advice/doctors-hospitals",
            ),
            exclude=(r"/agenturen/", r"/agence/", r"/agenzia/", r"/agency/", r"/content/css/"),
            noise_selectors=(".m-teaser-topic", ".c-topic-teaser-m", ".m-contact", ".m-rating"),
            notes="Insurer content: product-specific (CSS). Use for CSS models/processes, not as law.",
        ),
        SiteProfile(
            key="chch",
            name="ch.ch – Portal der Schweizer Behörden",
            base_url="https://www.ch.ch",
            kind="authority",
            description="Plain-language explanations of health insurance by the federal/cantonal authorities.",
            include=(
                r"krankenkasse", r"krankenversicherung", r"assurance-maladie", r"cassa-malati",
                r"assicurazione-malattie", r"health-insurance", r"praemienverbilligung",
                r"/gesundheit/", r"/sante/", r"/salute/", r"/health/",
            ),
            follow_depth=1,
        ),
        SiteProfile(
            key="priminfo",
            name="Priminfo (BAG-Prämienrechner)",
            base_url="https://www.priminfo.admin.ch",
            kind="authority",
            description="Official BAG premium site: models, deductibles, premium reductions, key figures, FAQ.",
            languages=("de", "fr", "it"),
            use_sitemap=False,
            seeds=("/de/praemien", "/de/faq", "/de/anleitung"),
            follow_depth=2,
            exclude=(r"/downloads/archiv", r"datenschutz"),
            noise_selectors=(".search-results", ".filter", "[class*=filter]", ".no-results"),
            notes="No sitemap; pages are found by following links. Premium tables are open data, not scraped.",
        ),
        SiteProfile(
            key="kvg",
            name="Gemeinsame Einrichtung KVG",
            base_url="https://www.kvg.org",
            kind="authority",
            description="Common Institution under the KVG: EU/EFTA coverage, treatment abroad, cost sharing for cross-border cases.",
            default_lang="de",
            main_selectors=(".page-wrapper",),
            noise_selectors=(
                ".page-header__breadcrumbs", ".page-header__parent-wrapper", ".page-header__nav",
                ".search-overlay", ".navigation-overlay", ".search-form", ".primary-navigation",
                ".meta-dropdown", ".header-wrapper",
            ),
        ),
        SiteProfile(
            key="ombudsman",
            name="Ombudsman Krankenversicherung",
            base_url="https://om-kv.ch",
            kind="ombudsman",
            description="Independent ombudsman for disputes with health insurers: where to refer users.",
            default_lang="de",
            follow_depth=2,
            exclude=(r"/wp-admin", r"/wp-json", r"/feed"),
        ),
        SiteProfile(
            key="ahviv",
            name="Informationsstelle AHV/IV",
            base_url="https://www.ahv-iv.ch",
            kind="authority",
            description="Supplementary benefits (EL) reimburse Franchise/Selbstbehalt; cantonal premium-reduction offices.",
            languages=("de", "fr", "it"),
            use_sitemap=False,  # robots.txt: "do not use sitemap"
            seeds=(
                "/de/Sozialversicherungen/Ergänzungsleistungen-EL/Krankheits-und-Behinderungskosten",
                "/de/Kontakte/Kantonale-Stellen-zur-Prämienverbilligung",
            ),
            notes="Two pages only: EL illness costs and the cantonal premium-reduction offices.",
        ),
    ]
}
