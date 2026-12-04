# Curation report

Which crawled sources went into the RAG corpus (rules: `bag_scraper/curation.py`).

| Site / type | Kept | Dropped | Kept text (MB) | Dropped text (MB) |
| --- | ---: | ---: | ---: | ---: |
| ahviv/page | 2 | 0 | 0.0 | 0.0 |
| bag/document | 41 | 3582 | 0.6 | 221.1 |
| bag/page | 192 | 364 | 1.0 | 2.3 |
| chch/page | 54 | 0 | 0.2 | 0.0 |
| css/document | 56 | 663 | 0.5 | 8.1 |
| css/page | 494 | 69 | 2.0 | 0.3 |
| curated/page | 27 | 0 | 0.0 | 0.0 |
| fedlex/page | 1381 | 0 | 1.5 | 0.0 |
| kvg/document | 85 | 220 | 0.3 | 3.2 |
| kvg/page | 103 | 46 | 0.2 | 0.1 |
| ombudsman/document | 3 | 18 | 0.3 | 1.3 |
| ombudsman/page | 12 | 6 | 0.0 | 0.0 |
| priminfo/document | 6 | 53 | 0.0 | 7.0 |
| priminfo/page | 63 | 0 | 0.3 | 0.0 |
| provider/page | 2 | 0 | 0.0 | 0.0 |

## Why sources were dropped

| Reason | Sources |
| --- | ---: |
| not on the consumer allow-list | 3142 |
| not basic-insurance material | 663 |
| too long for customer information | 422 |
| specialist page | 364 |
| form, certificate or checklist | 185 |
| kvg.org document for insurers/providers or about the organisation | 60 |
| non-health CSS product | 55 |
| kvg.org page for insurers/providers or about the organisation | 41 |
| legislative/administrative | 29 |
| mostly fragments | 18 |
| older annual report | 18 |
| form page | 10 |
| imprint / privacy page of the site | 9 |
| low letter ratio 0.11 | 3 |
| low letter ratio 0.42 | 1 |
| low letter ratio 0.28 | 1 |

## Kept documents (PDFs)

- [bag] 01. Faktenblatt: Wechsel der Krankenkasse – Information für Versicherte PDF 112.61 kB 29. September 2026 (de) – https://www.bag.admin.ch/dam/de/sd-web/92VbSMPCd--v/PG27-FB-Versichererwechsel_DE.pdf
- [bag] 04. Faktenblatt: Festlegung der Krankenversicherungsprämien und deren Genehmigung durch das Bundesamt für Gesundheit (BAG) PDF 137.29 kB 29. September 2026 (de) – https://www.bag.admin.ch/dam/de/sd-web/rzoLdzV3Etbk/PG27-FB-Pr%C3%A4miengenehmigung_DE.pdf
- [bag] 05. Faktenblatt: Prämienverbilligung PDF 107.92 kB 29. September 2026 (de) – https://www.bag.admin.ch/dam/de/sd-web/AkafhnrJfHSO/PG27-FB-Pr%C3%A4mienverbilligung_DE.pdf
- [bag] 08. Faktenblatt: Mittlere Prämie: Kennzahl für die Entwicklung der Prämien der obligatorischen Krankenpflegeversicherung PDF 121.52 kB 29. September 2026 (de) – https://www.bag.admin.ch/dam/de/sd-web/UDgUrx0UrTXP/PG27-FB-Mittlere%20Pr%C3%A4mie_DE.pdf
- [bag] Antworten auf häufig gestellte Fragen zum differenzierten Selbstbehalt PDF 240.64 kB 14. März 2024 (de) – https://www.bag.admin.ch/dam/de/sd-web/-IX4fZik4WGr/antworten-auf-haeufig-gestellte-fragen-zum-differenzierten-selbstbehalt.pdf
- [bag] Die obligatorische Krankenversicherung (Ratgeber) Ratgeber: Die obligatorische Krankenversicherung PDF 489.51 kB 20. März 2026 (de) – https://www.bag.admin.ch/dam/de/sd-web/eW3bxVwcU0qg/BAG_Ratgeber_Obligatorische_KV_d.pdf
- [bag] Faktenblatt: Franchisen in der obligatorischen Krankenpflegeversicherung PDF 103.41 kB 28. Juni 2017 (de) – https://www.bag.admin.ch/dam/de/sd-web/yo6zADEPJNWK/faktenblatt-franchisen.pdf
- [bag] Faktenblatt: Prämienregionen in der obligatorischen Krankenpflege-versicherung (OKP) PDF 52.58 kB 24. Mai 2024 (de) – https://www.bag.admin.ch/dam/de/sd-web/DMKQLbZIkPNL/faktenblatt-praemienregionen-stand-maerz-2024.pdf
- [bag] Häufige Fragen (FAQ) zur Versichertenkarte PDF 168.60 kB 5. Juli 2023 (de) – https://www.bag.admin.ch/dam/de/sd-web/0Yfu7kv4Fhsz/faq-versichertenkarte.pdf
- [bag] Informationsblatt: Rabatte bei Wahlfranchisen PDF 98.75 kB 28. Juni 2017 (de) – https://www.bag.admin.ch/dam/de/sd-web/gZfv-B9KIXZU/infoblatt-rabatte-bei-wahlfranchisen.pdf
- [bag] Lavoratori frontalieri residenti in Italia che lavorano in Svizzera – Diritti e doveri dei familiari a carico (nur in italienisch verfügbar) PDF 198.64 kB 8. Mä (de) – https://www.bag.admin.ch/dam/de/sd-web/jDWEGVYc-IY5/angehoerige-von-grenzgaenger-aus-italien-mit-arbeitsort-ch.pdf
- [bag] Prämienberatung PDF 655.92 kB 17. September 2026 (de) – https://www.bag.admin.ch/dam/de/sd-web/ZUZ4kwDN4gnu/Pr%C3%A4mienberatung%202027.pdf
- [bag] Q&A: Direkte Abrechnung der Pflegeleistungen - Fallbeispiele PDF 137.54 kB 8. Mai 2024 (de) – https://www.bag.admin.ch/dam/de/sd-web/SXnkS9EgWjte/faq-direkte-abrechnung-pflegeleistungen.pdf
- [bag] Verzeichnis der zugelassenen Krankenversicherer, September 2026 PDF 257.07 kB 29. September 2026 (de) – https://www.bag.admin.ch/dam/de/sd-web/JANGrUWZDAtT/Verzeichnis%20der%20zugelassenen%20Krankenversicherer.pdf
- [bag] 01. Fiche d'information: Changement de caisse-maladie : ce qu’un assuré doit savoir PDF 119.32 kB 29 septembre 2026 (fr) – https://www.bag.admin.ch/dam/fr/sd-web/92VbSMPCd--v/PG27-FB-Versichererwechsel_FR.pdf
- [bag] 04. Fiche d'information: Fixation des primes de l’assurance-maladie et approbation par l’Office fédéral de la santé publique (OFSP) PDF 147.10 kB 29 septembre 2 (fr) – https://www.bag.admin.ch/dam/fr/sd-web/rzoLdzV3Etbk/PG27-FB-Pr%C3%A4miengenehmigung_FR.pdf
- [bag] 05. Fiche d'information: Réduction des primes PDF 113.67 kB 29 septembre 2026 (fr) – https://www.bag.admin.ch/dam/fr/sd-web/AkafhnrJfHSO/PG27-FB-Pr%C3%A4mienverbilligung_FR.pdf
- [bag] 08. Fiche d'information: Prime moyenne : un chiffre-clé pour l’évolution des primes dans l’assurance obligatoire des soins PDF 127.18 kB 29 septembre 2026 (fr) – https://www.bag.admin.ch/dam/fr/sd-web/UDgUrx0UrTXP/PG27-FB-Mittlere%20Pr%C3%A4mie_FR.pdf
- [bag] FAQ : facturation directe des soins infirmiers – exemples de cas PDF 108.47 kB 8 mai 2024 (fr) – https://www.bag.admin.ch/dam/fr/sd-web/SXnkS9EgWjte/faq-direkte-abrechnung-pflegeleistungen.pdf
- [bag] Fiche d'information : Régions de primes dans l’assurance obligatoire des soins (AOS) PDF 135.79 kB 24 mai 2024 (fr) – https://www.bag.admin.ch/dam/fr/sd-web/DMKQLbZIkPNL/faktenblatt-praemienregionen-stand-maerz-2024.pdf
- [bag] Fiche d'information sur les rabais pour les franchises à option PDF 96.88 kB 28 juin 2017 (fr) – https://www.bag.admin.ch/dam/fr/sd-web/gZfv-B9KIXZU/infoblatt-rabatte-bei-wahlfranchisen.pdf
- [bag] Fiche d’information: Les franchises dans l’assurance obligatoire des soins PDF 198.10 kB 28 juin 2017 (fr) – https://www.bag.admin.ch/dam/fr/sd-web/yo6zADEPJNWK/faktenblatt-franchisen.pdf
- [bag] Foire aux questions (FAQ) concernant la carte d'assuré PDF 174.32 kB 5 juillet 2023 (fr) – https://www.bag.admin.ch/dam/fr/sd-web/0Yfu7kv4Fhsz/faq-versichertenkarte.pdf
- [bag] Foire aux questions fréquentes concernant la quote-part différenciée PDF 238.85 kB 14 mars 2024 (fr) – https://www.bag.admin.ch/dam/fr/sd-web/-IX4fZik4WGr/antworten-auf-haeufig-gestellte-fragen-zum-differenzierten-selbstbehalt.pdf
- [bag] L'assurance maladie obligatoire (Guide) Guide : L'assurance maladie obligatoire PDF 404.53 kB 20 mars 2026 (fr) – https://www.bag.admin.ch/dam/fr/sd-web/eW3bxVwcU0qg/BAG_Ratgeber_Obligatorische_KV_f.pdf
- [bag] Lavoratori frontalieri residenti in Italia che lavorano in Svizzera – Diritti e doveri dei familiari a carico (disponible uniquement en italien) PDF 198.64 kB 8 (fr) – https://www.bag.admin.ch/dam/fr/sd-web/CWLffvvR5kvF/angehoerige-von-grenzgaenger-aus-italien-mit-arbeitsort-ch.pdf
- [bag] Primes-Conseil PDF 675.18 kB 17 septembre 2026 (fr) – https://www.bag.admin.ch/dam/fr/sd-web/ZUZ4kwDN4gnu/Primes-conseil%202027.pdf
- [bag] Vos questions, nos réponses - L’assurance-maladie obligatoire en bref PDF 515.38 kB 7 février 2018 (fr) – https://www.bag.admin.ch/dam/fr/sd-web/bIaz0lb0VpUm/sie-fragen-wir-antworten-die-obligatorische-krankenversicherung-kurz-erkl%C3%A4rt.pdf
- [bag] 01. Scheda informativa: Cambiamento di cassa malati – Informazioni per gli assicurati PDF 115.25 kB 29 settembre 2026 (it) – https://www.bag.admin.ch/dam/it/sd-web/92VbSMPCd--v/PG27-FB-Versichererwechsel_IT.pdf
- [bag] 04. Scheda informativa: Fissazione dei premi dell’assicurazione malattie e approvazione da parte dell’Ufficio federale della sanità pubblica (UFSP) PDF 142.78 k (it) – https://www.bag.admin.ch/dam/it/sd-web/rzoLdzV3Etbk/PG27-FB-Pr%C3%A4miengenehmigung_IT.pdf
- [bag] 05. Scheda informativa: Riduzione dei premi PDF 109.73 kB 29 settembre 2026 (it) – https://www.bag.admin.ch/dam/it/sd-web/AkafhnrJfHSO/PG27-FB-Pr%C3%A4mienverbilligung_IT.pdf
- [bag] 08. Scheda informativa: Premio medio: indicatore dell’evoluzione dei premi dell’assicurazione obbligatoria delle cure medico-sanitarie PDF 123.01 kB 29 settembr (it) – https://www.bag.admin.ch/dam/it/sd-web/UDgUrx0UrTXP/PG27-FB-Mittlere%20Pr%C3%A4mie_IT.pdf
- [bag] Cambiamento nell'assicurazione obbligatoria delle cure medico-sanitarie Spiegazione dei concetti PDF 89.88 kB 21 febbraio 2025 (it) – https://www.bag.admin.ch/dam/it/sd-web/UaUqe-X7nP5h/wechsel-in-der-okp-erklaerung-begriffe-2025.pdf
- [bag] Consigli-Premi PDF 648.38 kB 17 settembre 2026 (it) – https://www.bag.admin.ch/dam/it/sd-web/ZUZ4kwDN4gnu/Consigli%20sui%20premi%202027.pdf
- [bag] Domande più frequenti (FAQ) sulla tessera d'assicurato PDF 167.24 kB 5 luglio 2023 (it) – https://www.bag.admin.ch/dam/it/sd-web/0Yfu7kv4Fhsz/faq-versichertenkarte.pdf
- [bag] L'assicurazione malattie obbligatoria (Guida) Guida: L'assicurazione malattie obbligatoria PDF 480.60 kB 20 marzo 2026 (it) – https://www.bag.admin.ch/dam/it/sd-web/eW3bxVwcU0qg/BAG_Ratgeber_Obligatorische_KV_i.pdf
- [bag] Lavoratori frontalieri residenti in Italia che lavorano in Svizzera – Diritti e doveri dei familiari a carico PDF 198.64 kB 8 marzo 2022 (it) – https://www.bag.admin.ch/dam/it/sd-web/VCH9YS6wMStK/angehoerige-von-grenzgaenger-aus-italien-mit-arbeitsort-ch.pdf
- [bag] Risposte alle domande frequenti sull’aliquota percentuale differenziata PDF 238.33 kB 14 marzo 2024 (it) – https://www.bag.admin.ch/dam/it/sd-web/-IX4fZik4WGr/antworten-auf-haeufig-gestellte-fragen-zum-differenzierten-selbstbehalt.pdf
- [bag] Scheda informativa sugli sconti per franchigie opzionali PDF 96.70 kB 28 giugno 2017 (it) – https://www.bag.admin.ch/dam/it/sd-web/gZfv-B9KIXZU/infoblatt-rabatte-bei-wahlfranchisen.pdf
- [bag] Scheda informativa: Franchigie nell’assicurazione obbligatoria delle cure medico-sanitarie PDF 195.28 kB 28 giugno 2017 (it) – https://www.bag.admin.ch/dam/it/sd-web/yo6zADEPJNWK/faktenblatt-franchisen.pdf
- [bag] Scheda informativa: Regioni di premio dell’assicurazione obbligatoria delle cure medico-sanitarie (AOMS) PDF 134.14 kB 24 maggio 2024 (it) – https://www.bag.admin.ch/dam/it/sd-web/DMKQLbZIkPNL/faktenblatt-praemienregionen-stand-maerz-2024.pdf
- [css] Berechnung der Kostenbeteiligung (Franchise und Selbstbehalt) (de) – https://www.css.ch/content/dam/css/de/documents/privatkunden/richtig-versichert/96_d_berechnung_kostenbeteiligung.pdf
- [css] Berechnung der Kostenbeteiligung bei Multimed (de) – https://www.css.ch/content/dam/css/de/documents/privatkunden/richtig-versichert/571_d_multimed_berechnung_kostenbeteiligung.pdf
- [css] Kundeninformation – Bilaterale Verträge (OKP) (de) – https://www.css.ch/content/dam/css/de/documents/privatkunden/richtig-versichert/532-d-css-kundeninfo-okp-bilaterale-vertraege.pdf
- [css] Produktblatt - Callmed (de) – https://www.css.ch/content/dam/css/de/documents/privatkunden/richtig-versichert/produktblatt/507_d_produktblatt_callmed.pdf
- [css] Produktblatt - Gesundheitspraxisversicherung (de) – https://www.css.ch/content/dam/css/de/documents/privatkunden/richtig-versichert/produktblatt/548_d_produktblatt_gesundheitspraxisversicherung.pdf
- [css] Produktblatt - Hausarzt-Modell (de) – https://www.css.ch/content/dam/css/de/documents/privatkunden/richtig-versichert/produktblatt/504_d_produktblatt_hausarzt_modell.pdf
- [css] Produktblatt - Obligatorische Krankenpflegeversicherung (de) – https://www.css.ch/content/dam/css/de/documents/privatkunden/richtig-versichert/produktblatt/531_d_produktblatt_okp.pdf
- [css] Produktblatt Multimed (de) – https://www.css.ch/content/dam/css/de/documents/privatkunden/richtig-versichert/produktblatt/510_d_produktblatt_multimed.pdf
- [css] Produktblatt – Grenzgänger Deutschland (de) – https://www.css.ch/content/dam/css/de/documents/privatkunden/richtig-versichert/produktblatt/589_d_produktblatt_grenzgaenger_deutschland.pdf
- [css] Produktblatt – Grenzgänger Österreich (de) – https://www.css.ch/content/dam/css/de/documents/privatkunden/richtig-versichert/produktblatt/590_d_produktblatt_grenzgaenger_oesterreich.pdf
- [css] Reglement - Callmed (de) – https://www.css.ch/content/dam/css/de/documents/privatkunden/richtig-versichert/reglement/407_d_css_reglement_callmed.pdf
- [css] Reglement - Gesundheitspraxisversicherung (de) – https://www.css.ch/content/dam/css/de/documents/privatkunden/richtig-versichert/reglement/403_d_css_reglement_gesundheitspraxis.pdf
- [css] Reglement - Hausarztversicherung Profit, Ausgabe 01.2026 (de) – https://www.css.ch/content/dam/css/de/documents/privatkunden/richtig-versichert/reglement/404_d_css_reglement_profit_hausarzt_ausgabe-01.2026.pdf
- [css] Reglement - Multimed (de) – https://www.css.ch/content/dam/css/de/documents/privatkunden/richtig-versichert/reglement/570_d_css_reglement_multimed.pdf
- [css] Reglement - Versicherungen nach KVG (de) – https://www.css.ch/content/dam/css/de/documents/privatkunden/richtig-versichert/reglement/401_d_css_reglement_okp.pdf
- [css] So funktioniert die Rechnungskontrolle (de) – https://www.css.ch/content/dam/css/de/documents/privatkunden/richtig-versichert/06652_d_css_lesehilfe_rechnungskontrolle.pdf
- [css] Wichtiges in Kürze - Callmed (de) – https://www.css.ch/content/dam/css/de/documents/privatkunden/richtig-versichert/produktblatt/408_d_wik_callmed.pdf
- [css] Wichtiges in Kürze - Gesundheitspraxisversicherung (de) – https://www.css.ch/content/dam/css/de/documents/privatkunden/richtig-versichert/produktblatt/473_d_wik_gpv_gesundheitszentrum.pdf
- [css] Wichtiges in Kürze - Hausarzt-Modell (de) – https://www.css.ch/content/dam/css/de/documents/privatkunden/richtig-versichert/produktblatt/405_d_css_wik_hausarzt_modell.pdf
- [css] Wichtiges in Kürze - Multimed (de) – https://www.css.ch/content/dam/css/de/documents/privatkunden/richtig-versichert/produktblatt/410_d_wik_multimed.pdf
- [css] Calcul de la participation aux coûts (Franchise et quote-part) (fr) – https://www.css.ch/content/dam/css/fr/documents/privatkunden/richtig-versichert/96_f_berechnung_kostenbeteiligung.pdf
- [css] Calcul de la participation aux coûts pour Multimed (fr) – https://www.css.ch/content/dam/css/fr/documents/privatkunden/richtig-versichert/571_f_multimed_berechnung_kostenbeteiligung.pdf
- [css] Fiche produit - Assurance Cabinets de santé (fr) – https://www.css.ch/content/dam/css/fr/documents/privatkunden/richtig-versichert/produktblatt/548_f_produktblatt_gesundheitspraxisversicherung.pdf
- [css] Fiche produit - Assurance obligatoire des soins (fr) – https://www.css.ch/content/dam/css/fr/documents/privatkunden/richtig-versichert/produktblatt/531_f_produktblatt_okp.pdf
- [css] Fiche produit - Callmed (fr) – https://www.css.ch/content/dam/css/fr/documents/privatkunden/richtig-versichert/produktblatt/507_f_produktblatt_callmed.pdf
- [css] Fiche produit - Modèle du médecin de famille CSS (fr) – https://www.css.ch/content/dam/css/fr/documents/privatkunden/richtig-versichert/produktblatt/504_f_produktblatt_hausarzt_modell.pdf
- [css] Fiche produit - Multimed (fr) – https://www.css.ch/content/dam/css/fr/documents/privatkunden/richtig-versichert/produktblatt/510_f_produktblatt_multimed.pdf
- [css] Information à la clientèle – des accords bilatéraux (AOS) (fr) – https://www.css.ch/content/dam/css/fr/documents/privatkunden/richtig-versichert/532-f-css-kundeninfo-okp-bilaterale-vertraege.pdf
- [css] L'essentiel en deux mots - Assurance Cabinets de santé (fr) – https://www.css.ch/content/dam/css/fr/documents/privatkunden/richtig-versichert/produktblatt/473_f_wik_gpv_gesundheitszentrum.pdf
- [css] L'essentiel en deux mots - Callmed (fr) – https://www.css.ch/content/dam/css/fr/documents/privatkunden/richtig-versichert/produktblatt/408_f_wik_callmed.pdf
- [css] L'essentiel en deux mots - Modèle du médecin de famille (fr) – https://www.css.ch/content/dam/css/fr/documents/privatkunden/richtig-versichert/produktblatt/405_f_css_wik_hausarzt_modell.pdf
- [css] L’essentiel en deux mots - Multimed (fr) – https://www.css.ch/content/dam/css/fr/documents/privatkunden/richtig-versichert/produktblatt/410_f_wik_multimed.pdf
- [css] Quel est le principe du contrôle des factures (fr) – https://www.css.ch/content/dam/css/fr/documents/privatkunden/richtig-versichert/06652_f_css_lesehilfe_rechnungskontrolle.pdf
- [css] Règlement - Assurance Cabinets de santé (fr) – https://www.css.ch/content/dam/css/fr/documents/privatkunden/richtig-versichert/reglement/403_f_css_reglement_gesundheitspraxis.pdf
- [css] Règlement - Assurances selon la LAMal (fr) – https://www.css.ch/content/dam/css/fr/documents/privatkunden/richtig-versichert/reglement/401_f_css_reglement_okp.pdf
- [css] Règlement - Callmed (fr) – https://www.css.ch/content/dam/css/fr/documents/privatkunden/richtig-versichert/reglement/407_f_css_reglement_callmed.pdf
- [css] Règlement - Multimed (fr) – https://www.css.ch/content/dam/css/fr/documents/privatkunden/richtig-versichert/reglement/570_f_css_reglement_multimed.pdf
- [css] Réglement - Assurance du médecin de famille Profit, Edition 01.2026 (fr) – https://www.css.ch/content/dam/css/fr/documents/privatkunden/richtig-versichert/reglement/404_f_css_reglement_profit_hausarzt_ausgabe-01.2026.pdf
- [css] Calcolo della partecipazione ai costi (Franchigia e quota-parte) (it) – https://www.css.ch/content/dam/css/it/documents/privatkunden/richtig-versichert/96_i_berechnung_kostenbeteiligung.pdf
- [css] Calcolo della partecipazione ai costi per Multimed (it) – https://www.css.ch/content/dam/css/it/documents/privatkunden/richtig-versichert/571_i_multimed_berechnung_kostenbeteiligung.pdf
- [css] Ecco come funziona il controllo della fattura (it) – https://www.css.ch/content/dam/css/it/documents/privatkunden/richtig-versichert/06652_i_css_lesehilfe_rechnungskontrolle.pdf
- [css] Foglio di prodotto - Callmed (it) – https://www.css.ch/content/dam/css/it/documents/privatkunden/richtig-versichert/produktblatt/507_i_produktblatt_callmed.pdf
- [css] Informazione alla clientela – Accordi bilaterali (AOMS) (it) – https://www.css.ch/content/dam/css/it/documents/privatkunden/richtig-versichert/532-i-css-kundeninfo-okp-bilaterale-vertraege.pdf
- [css] Informazioni principali in breve - Assicurazione Studi medici della salute (it) – https://www.css.ch/content/dam/css/it/documents/privatkunden/richtig-versichert/produktblatt/473_i_wik_gpv_gesundheitszentrum.pdf
- [css] Informazioni principali in breve - Callmed (it) – https://www.css.ch/content/dam/css/it/documents/privatkunden/richtig-versichert/produktblatt/408_i_wik_callmed.pdf
- [css] Informazioni principali in breve - Modello del medico di famiglia (it) – https://www.css.ch/content/dam/css/it/documents/privatkunden/richtig-versichert/produktblatt/405_i_css_wik_hausarzt_modell.pdf
- [css] Informazioni principali in breve - Multimed (it) – https://www.css.ch/content/dam/css/it/documents/privatkunden/richtig-versichert/produktblatt/410_i_wik_multimed.pdf
- [css] Regolamento - Assicurazione Studi medici della salute (it) – https://www.css.ch/content/dam/css/it/documents/privatkunden/richtig-versichert/reglement/403_i_css_reglement_gesundheitspraxis.pdf
- [css] Regolamento - Assicurazione del medico di famiglia Profit, Edizione 01.2026 (it) – https://www.css.ch/content/dam/css/it/documents/privatkunden/richtig-versichert/reglement/404_i_css_reglement_profit_hausarzt_ausgabe-01.2026.pdf
- [css] Regolamento - Assicurazioni secondo la LAMal (it) – https://www.css.ch/content/dam/css/it/documents/privatkunden/richtig-versichert/reglement/401_i_css_reglement_okp.pdf
- [css] Regolamento - Callmed (it) – https://www.css.ch/content/dam/css/it/documents/privatkunden/richtig-versichert/reglement/407_i_css_reglement_callmed.pdf
- [css] Regolamento - Multimed (it) – https://www.css.ch/content/dam/css/it/documents/privatkunden/richtig-versichert/reglement/570_i_css_reglement_multimed.pdf
- [css] Scheda del prodotto - Assicurazione Studi medici della salute (it) – https://www.css.ch/content/dam/css/it/documents/privatkunden/richtig-versichert/produktblatt/548_i_produktblatt_gesundheitspraxisversicherung.pdf
- [css] Scheda del prodotto - Assicurazione obbligatoria delle cure medico-sanitarie (it) – https://www.css.ch/content/dam/css/it/documents/privatkunden/richtig-versichert/produktblatt/531_i_produktblatt_okp.pdf
- [css] Scheda del prodotto - Modello del medico di famiglia CSS (it) – https://www.css.ch/content/dam/css/it/documents/privatkunden/richtig-versichert/produktblatt/504_i_produktblatt_hausarzt_modell.pdf
- [css] Scheda del prodotto - Multimed (it) – https://www.css.ch/content/dam/css/it/documents/privatkunden/richtig-versichert/produktblatt/510_i_produktblatt_multimed.pdf
- [kvg] 2024_10_trattamenti-di-emergenza.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_10_trattamenti-di-emergenza.pdf
- [kvg] 2024_de_ausnahmen-von-der-versicherungspflicht.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_de_ausnahmen-von-der-versicherungspflicht.pdf
- [kvg] 2024_de_befreiung-bei-aus-oder-weiterbildung-in-der-schweiz.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_de_befreiung-bei-aus-oder-weiterbildung-in-der-schweiz.pdf
- [kvg] 2024_de_befreiung-fur-personen-mit-einer-auslandischen-privatversicherung.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_de_befreiung-fur-personen-mit-einer-auslandischen-privatversicherung.pdf
- [kvg] 2024_de_befreiung-infolge-doppelbelastung.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_de_befreiung-infolge-doppelbelastung.pdf
- [kvg] 2024_de_befreiung-von-personen-mit-aufenthalt-ohne-erwerbstatigkeit.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_de_befreiung-von-personen-mit-aufenthalt-ohne-erwerbstatigkeit.pdf
- [kvg] 2024_de_en_da1-informationen.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_de_en_da1-informationen.pdf
- [kvg] 2024_de_en_da1-sachleistungsanspruch-bei-arbeitsunfall-und-berufskrankheit.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_de_en_da1-sachleistungsanspruch-bei-arbeitsunfall-und-berufskrankheit.pdf
- [kvg] 2024_de_en_s3-informationen.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_de_en_s3-informationen.pdf
- [kvg] 2024_de_en_s3-medizinische-behandlung-eines-ehemaligen-grenzgangers.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_de_en_s3-medizinische-behandlung-eines-ehemaligen-grenzgangers.pdf
- [kvg] 2024_de_fr_it_en_informationen-zu-den-dokumenten.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_de_fr_it_en_informationen-zu-den-dokumenten.pdf
- [kvg] 2024_de_optionsrecht-im-allgemeinen.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_de_optionsrecht-im-allgemeinen.pdf
- [kvg] 2024_de_versicherungspflicht_download_befreiung-2_5.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_de_versicherungspflicht_download_befreiung-2_5.pdf
- [kvg] 2024_de_versicherungspflicht_optionsrecht-grenzgaenger.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_de_versicherungspflicht_optionsrecht-grenzgaenger.pdf
- [kvg] 2024_faq.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_faq.pdf
- [kvg] 2024_it_nur_de_grenzgaenger_bge_de_information-formelle-und-nicht-formelle-befreiung.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_it_nur_de_grenzgaenger_bge_de_information-formelle-und-nicht-formelle-befreiung.pdf
- [kvg] 2024_s1_de_en_eintragung-im-wohnstaat-1.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_s1_de_en_eintragung-im-wohnstaat-1.pdf
- [kvg] 2024_s1_de_en_eintragung-im-wohnstaat.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_s1_de_en_eintragung-im-wohnstaat.pdf
- [kvg] 2024_s1_de_en_informationen.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_s1_de_en_informationen.pdf
- [kvg] 2024_s2-de_en_informationen.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_s2-de_en_informationen.pdf
- [kvg] 2024_s2_de_en_anspruch-auf-eine-geplante-behandlung.pdf (de) – https://www.kvg.org/wp-content/uploads/2024_s2_de_en_anspruch-auf-eine-geplante-behandlung.pdf
- [kvg] assistenza-in-svizzera-per-i-residenti-di-campione-ditalia.pdf (de) – https://www.kvg.org/wp-content/uploads/assistenza-in-svizzera-per-i-residenti-di-campione-ditalia.pdf
- [kvg] choix-du-systeme-dassurance-maladie-12.pdf (de) – https://www.kvg.org/wp-content/uploads/choix-du-systeme-dassurance-maladie-12.pdf
- [kvg] choix-du-systeme-dassurance-maladie.pdf (de) – https://www.kvg.org/wp-content/uploads/choix-du-systeme-dassurance-maladie.pdf
- [kvg] leistungsabrechnung-de-tires-garant.pdf (de) – https://www.kvg.org/wp-content/uploads/leistungsabrechnung-de-tires-garant.pdf
- [kvg] leistungsabrechnung-de-tires-payant.pdf (de) – https://www.kvg.org/wp-content/uploads/leistungsabrechnung-de-tires-payant.pdf
- [kvg] pv-rechnungsbeispiel-2026.pdf (de) – https://www.kvg.org/wp-content/uploads/pv-rechnungsbeispiel-2026.pdf
- [kvg] s2-anspruch-auf-eine-geplante-behandlung-1-1.pdf (de) – https://www.kvg.org/wp-content/uploads/s2-anspruch-auf-eine-geplante-behandlung-1-1.pdf
- [kvg] s2-anspruch-auf-eine-geplante-behandlung.pdf (de) – https://www.kvg.org/wp-content/uploads/s2-anspruch-auf-eine-geplante-behandlung.pdf
- [kvg] verzeichnis-verbindungsstellen-1.pdf (de) – https://www.kvg.org/wp-content/uploads/verzeichnis-verbindungsstellen-1.pdf
- [kvg] zuständige kantonale Behörde (de) – https://www.kvg.org/wp-content/uploads/2024_de_zustaendige_kantonale-stellen_10_2023.pdf
- [kvg] 20240618-nouveau-calcul-cdr-2021-gtin-sans-inscription-ls.pdf (fr) – https://www.kvg.org/wp-content/uploads/20240618-nouveau-calcul-cdr-2021-gtin-sans-inscription-ls.pdf
- [kvg] 20241223-gtin-sans-inscription-ls-utilisation-de-la-liste-de-correspondance-gtin-dans-la-cdr.pdf (fr) – https://www.kvg.org/wp-content/uploads/20241223-gtin-sans-inscription-ls-utilisation-de-la-liste-de-correspondance-gtin-dans-la-cdr.pdf
- [kvg] 2024_de_fr_it_en_informationen-zu-den-dokumenten-1.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_de_fr_it_en_informationen-zu-den-dokumenten-1.pdf
- [kvg] 2024_fr_da1-droit-aux-prestations-accidents-du-travail-et-maladies-professionelles.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_fr_da1-droit-aux-prestations-accidents-du-travail-et-maladies-professionelles.pdf
- [kvg] 2024_fr_da1-informations.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_fr_da1-informations.pdf
- [kvg] 2024_fr_droit-doption-des-frontaliers.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_fr_droit-doption-des-frontaliers.pdf
- [kvg] 2024_fr_droit-doption-en-general.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_fr_droit-doption-en-general.pdf
- [kvg] 2024_fr_exceptions-a-lobligation-de-sassurer.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_fr_exceptions-a-lobligation-de-sassurer.pdf
- [kvg] 2024_fr_exemption-a-la-suite-dune-double-assurance.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_fr_exemption-a-la-suite-dune-double-assurance.pdf
- [kvg] 2024_fr_exemption-a-la-suite-dune-formation-ou-dun-perfectionnement-en-suisse.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_fr_exemption-a-la-suite-dune-formation-ou-dun-perfectionnement-en-suisse.pdf
- [kvg] 2024_fr_exemption-lors-dun-sejour-sans-activite-lucrative.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_fr_exemption-lors-dun-sejour-sans-activite-lucrative.pdf
- [kvg] 2024_fr_exemption-pour-les-personnes-ayant-une-assurance-privee-etrangere.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_fr_exemption-pour-les-personnes-ayant-une-assurance-privee-etrangere.pdf
- [kvg] 2024_fr_grenzgaenger_bge_information-en-matiere-dexcemption-formelle-et-non-formelle.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_fr_grenzgaenger_bge_information-en-matiere-dexcemption-formelle-et-non-formelle.pdf
- [kvg] 2024_fr_nur_de_faq.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_fr_nur_de_faq.pdf
- [kvg] 2024_fr_obligation-de-sassurer-et-droit-doption.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_fr_obligation-de-sassurer-et-droit-doption.pdf
- [kvg] 2024_fr_s2-informations.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_fr_s2-informations.pdf
- [kvg] 2024_fr_s2_droit-aux-soins-programmes.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_fr_s2_droit-aux-soins-programmes.pdf
- [kvg] 2024_fr_s3-informations.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_fr_s3-informations.pdf
- [kvg] 2024_fr_s3-soins-medicaux-destines-a-un-ancien-travailleur-frontalier-dans-lancien-etat-dactivite.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_fr_s3-soins-medicaux-destines-a-un-ancien-travailleur-frontalier-dans-lancien-etat-dactivite.pdf
- [kvg] 2024_fr_versicherungspflicht_download_befreiung-2_5.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_fr_versicherungspflicht_download_befreiung-2_5.pdf
- [kvg] 2024_s1-fr_informations.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_s1-fr_informations.pdf
- [kvg] 2024_s1_fr_inscription-en-vue-de-beneficier-de-prestations-de-lassurance-maladie-1.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_s1_fr_inscription-en-vue-de-beneficier-de-prestations-de-lassurance-maladie-1.pdf
- [kvg] 2024_s1_fr_inscription-en-vue-de-beneficier-de-prestations-de-lassurance-maladie.pdf (fr) – https://www.kvg.org/wp-content/uploads/2024_s1_fr_inscription-en-vue-de-beneficier-de-prestations-de-lassurance-maladie.pdf
- [kvg] decompte-de-prestations-tiers-garant.pdf (fr) – https://www.kvg.org/wp-content/uploads/decompte-de-prestations-tiers-garant.pdf
- [kvg] decompte-de-prestations-tiers-payant.pdf (fr) – https://www.kvg.org/wp-content/uploads/decompte-de-prestations-tiers-payant.pdf
- [kvg] infoblatt-franzoesisch-2026.pdf (fr) – https://www.kvg.org/wp-content/uploads/infoblatt-franzoesisch-2026.pdf
- [kvg] l’autorité cantonale compétente (fr) – https://www.kvg.org/wp-content/uploads/2024_fr_website_kantonale-stellen_10_2023_fr.pdf
- [kvg] pv-exemple-de-calcul-2026.pdf (fr) – https://www.kvg.org/wp-content/uploads/pv-exemple-de-calcul-2026.pdf
- [kvg] 2024_de_fr_it_en_informationen-zu-den-dokumenten-2.pdf (it) – https://www.kvg.org/wp-content/uploads/2024_de_fr_it_en_informationen-zu-den-dokumenten-2.pdf
- [kvg] 2024_de_it_en_versicherungspflicht-und-optionsrecht.pdf (it) – https://www.kvg.org/wp-content/uploads/2024_de_it_en_versicherungspflicht-und-optionsrecht.pdf
- [kvg] 2024_it_da1-diritto-alle-prestazioni-infortuni-sul-lavore-e-malattie-professionali.pdf (it) – https://www.kvg.org/wp-content/uploads/2024_it_da1-diritto-alle-prestazioni-infortuni-sul-lavore-e-malattie-professionali.pdf
- [kvg] 2024_it_da1-informazioni.pdf (it) – https://www.kvg.org/wp-content/uploads/2024_it_da1-informazioni.pdf
- [kvg] 2024_it_diritto-dopzione-in-generale.pdf (it) – https://www.kvg.org/wp-content/uploads/2024_it_diritto-dopzione-in-generale.pdf
- [kvg] 2024_it_diritto-dopzione-per-frontalieri.pdf (it) – https://www.kvg.org/wp-content/uploads/2024_it_diritto-dopzione-per-frontalieri.pdf
- [kvg] 2024_it_eccezioni-allobbligo-dassicurazione-in-svizzera.pdf (it) – https://www.kvg.org/wp-content/uploads/2024_it_eccezioni-allobbligo-dassicurazione-in-svizzera.pdf
- [kvg] 2024_it_esenzione-dallobbligo-dassicurazione-in-caso-di-formazione-e-perfezionamento-in-svizzera.pdf (it) – https://www.kvg.org/wp-content/uploads/2024_it_esenzione-dallobbligo-dassicurazione-in-caso-di-formazione-e-perfezionamento-in-svizzera.pdf
- [kvg] 2024_it_esenzione-dallobbligo-dassicurazione-in-seguito-a-doppio-onere.pdf (it) – https://www.kvg.org/wp-content/uploads/2024_it_esenzione-dallobbligo-dassicurazione-in-seguito-a-doppio-onere.pdf
- [kvg] 2024_it_esenzione-per-persone-con-dimora-senza-attivita-lucrativa.pdf (it) – https://www.kvg.org/wp-content/uploads/2024_it_esenzione-per-persone-con-dimora-senza-attivita-lucrativa.pdf
- [kvg] 2024_it_esenzione-per-persone-con-unassicurazione-privata-estera.pdf (it) – https://www.kvg.org/wp-content/uploads/2024_it_esenzione-per-persone-con-unassicurazione-privata-estera.pdf
- [kvg] 2024_it_nur_de_faq.pdf (it) – https://www.kvg.org/wp-content/uploads/2024_it_nur_de_faq.pdf
- [kvg] 2024_it_s2-diritto-alle-cure-programmate.pdf (it) – https://www.kvg.org/wp-content/uploads/2024_it_s2-diritto-alle-cure-programmate.pdf
- [kvg] 2024_it_s2-informazioni.pdf (it) – https://www.kvg.org/wp-content/uploads/2024_it_s2-informazioni.pdf
- [kvg] 2024_it_s3-cure-mediche-di-un-ex-lavoratore-frontaliero-nel-paese-dove-ha-lavorato-in-precedenza.pdf (it) – https://www.kvg.org/wp-content/uploads/2024_it_s3-cure-mediche-di-un-ex-lavoratore-frontaliero-nel-paese-dove-ha-lavorato-in-precedenza.pdf
- [kvg] 2024_it_s3-informazioni.pdf (it) – https://www.kvg.org/wp-content/uploads/2024_it_s3-informazioni.pdf
- [kvg] 2024_it_versicherungspflicht_download_befreiung-2_5v.pdf (it) – https://www.kvg.org/wp-content/uploads/2024_it_versicherungspflicht_download_befreiung-2_5v.pdf
- [kvg] 2024_s1-it_iscrizioni-per-la-copertura-sanitaria-1.pdf (it) – https://www.kvg.org/wp-content/uploads/2024_s1-it_iscrizioni-per-la-copertura-sanitaria-1.pdf
- [kvg] 2024_s1-it_iscrizioni-per-la-copertura-sanitaria.pdf (it) – https://www.kvg.org/wp-content/uploads/2024_s1-it_iscrizioni-per-la-copertura-sanitaria.pdf
- [kvg] 2024_s1_it_informazioni.pdf (it) – https://www.kvg.org/wp-content/uploads/2024_s1_it_informazioni.pdf
- [kvg] conteggio-delle-prestazioni-tiers-garant.pdf (it) – https://www.kvg.org/wp-content/uploads/conteggio-delle-prestazioni-tiers-garant.pdf
- [kvg] conteggio-delle-prestazioni-tiers-payant.pdf (it) – https://www.kvg.org/wp-content/uploads/conteggio-delle-prestazioni-tiers-payant.pdf
- [kvg] infoblatt-deutsch-2026.pdf (it) – https://www.kvg.org/wp-content/uploads/infoblatt-deutsch-2026.pdf
- [kvg] l’autorità cantonale competente (it) – https://www.kvg.org/wp-content/uploads/2024_it_website_kantonale-stellen_10_2023_it.pdf
- [kvg] pv-esempio-di-calcolo-2026.pdf (it) – https://www.kvg.org/wp-content/uploads/pv-esempio-di-calcolo-2026.pdf
- [kvg] verzeichnis-verbindungsstellen.pdf (it) – https://www.kvg.org/wp-content/uploads/verzeichnis-verbindungsstellen.pdf
- [ombudsman] Jahresbericht lesen (de) – https://om-kv.ch/wp-content/uploads/2026/06/Jahresbericht-2025.pdf
- [ombudsman] Rapport annuel 2025 (fr) – https://om-kv.ch/wp-content/uploads/2026/06/rapport-annuel-2025.pdf
- [ombudsman] Rapporto annuale 2025 (it) – https://om-kv.ch/wp-content/uploads/2026/06/rapporto-annuale-2025.pdf
- [priminfo] PDF PDF-Dokument (de) – https://www.priminfo.admin.ch/downloads/medienmitteilung_2027_DE.pdf
- [priminfo] Änderung Franchise PDF-Dokument (de) – https://www.priminfo.admin.ch/downloads/09_Aenderung%20der%20Franchise_interaktiv_ACC_send.pdf
- [priminfo] Modification de franchise PDF-document (fr) – https://www.priminfo.admin.ch/downloads/09_Modification%20de%20la%20franchise_interactif_ACC_send.pdf
- [priminfo] PDF PDF-document (fr) – https://www.priminfo.admin.ch/downloads/medienmitteilung_2027_FR.pdf
- [priminfo] Cambiamento di franchigia PDF-documento (it) – https://www.priminfo.admin.ch/downloads/09_Cambiamento%20di%20franchigia_interattivo_ACC_send.pdf
- [priminfo] PDF PDF-documento (it) – https://www.priminfo.admin.ch/downloads/medienmitteilung_2027_IT.pdf
