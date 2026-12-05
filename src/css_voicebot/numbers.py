"""Turn spoken number words into digits, so the calculator gets amounts from any transcript.

Speech-to-text often writes amounts as words: "dreihundert Franken", "eintausendzweihundert",
"zwei tausend fünf hundert", Swiss German "drüühundert Franke" / "tuusig Stutz", French
"trois cents francs", "deux mille cinq cents", "mille deux cents".

`words_to_digits(text)` works on text already lower-cased and accent-folded (see intents._fold):
ü -> u, ä -> a, é -> e. Single small numbers ("ein", "eine", "un", "deux") are converted only right
before a currency or percent word, so "eine Rechnung" or "ein Beispiel" stay untouched.
"""

from __future__ import annotations

import re

# German + Swiss German morphemes (folded spelling) -> value. Longest match wins when splitting compounds.
DE_UNITS = {
    "eins": 1, "ein": 1, "eine": 1, "einem": 1, "einen": 1, "eis": 1, "ei": 1,
    "zwei": 2, "zwo": 2, "zwoi": 2, "zwee": 2,
    "drei": 3, "drui": 3, "druu": 3, "dru": 3, "dry": 3,
    "vier": 4, "vieri": 4,
    "funf": 5, "fuf": 5, "foif": 5, "fuuf": 5,
    "sechs": 6, "sachs": 6, "sachsi": 6,
    "sieben": 7, "siebe": 7, "sibe": 7, "sibni": 7,
    "acht": 8, "achti": 8,
    "neun": 9, "nun": 9, "nuun": 9, "nuni": 9,
}
DE_TEENS = {
    "zehn": 10, "zah": 10, "zani": 10, "elf": 11, "elfi": 11, "zwolf": 12, "zwolfi": 12,
    "dreizehn": 13, "vierzehn": 14, "funfzehn": 15, "sechzehn": 16, "siebzehn": 17,
    "achtzehn": 18, "neunzehn": 19,
}
DE_TENS = {
    "zwanzig": 20, "zwanzg": 20, "zwanzgi": 20, "dreissig": 30, "dreißig": 30, "drissg": 30,
    "vierzig": 40, "vierzg": 40, "funfzig": 50, "fufzg": 50, "funfzg": 50, "sechzig": 60, "sechzg": 60,
    "siebzig": 70, "sibezg": 70, "achtzig": 80, "achtzg": 80, "neunzig": 90, "nunzg": 90,
}
DE_HUNDRED = {"hundert": 100, "hunderd": 100, "hundred": 100}
DE_THOUSAND = {"tausend": 1000, "tusig": 1000, "tuusig": 1000, "tausig": 1000, "tuusg": 1000}
DE_AND = {"und", "u", "e"}  # "dreiundzwanzig", dialect "drüü-e-zwänzg"

FR = {
    "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8,
    "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15,
    "seize": 16, "vingt": 20, "vingts": 20, "trente": 30, "quarante": 40, "cinquante": 50,
    "soixante": 60, "septante": 70, "huitante": 80, "octante": 80, "nonante": 90,  # Swiss French
}
FR_HUNDRED = {"cent", "cents"}
FR_THOUSAND = {"mille", "milles"}

CURRENCY = r"(?:franken|franke|frankli|fr\.?|chf|stutz|francs?|franchi|prozent|%)"

_DE_PARTS = sorted(
    [*DE_UNITS, *DE_TEENS, *DE_TENS, *DE_HUNDRED, *DE_THOUSAND, *DE_AND], key=len, reverse=True
)


def _split_de(word: str) -> list[str] | None:
    """Split a German compound like 'eintausendzweihundertfunfzig' into morphemes, or None."""
    parts, i = [], 0
    while i < len(word):
        for p in _DE_PARTS:
            if word.startswith(p, i):
                parts.append(p)
                i += len(p)
                break
        else:
            return None
    return parts


def _value(parts: list[str]) -> int | None:
    """Evaluate German or French morphemes: units/tens add, hundert/cent multiply, tausend/mille scale."""
    total = current = small = 0
    seen = False
    prev = None
    for p in parts:
        if p in DE_AND or p == "et":
            continue
        if p in DE_HUNDRED or p in FR_HUNDRED:
            current += (small or 1) * 100
            small = 0
        elif p in DE_THOUSAND or p in FR_THOUSAND:
            total += (current + small or 1) * 1000
            current = small = 0
        elif p in ("vingt", "vingts") and prev == "quatre":  # quatre-vingt(s) = 80
            small = small - 4 + 80
        else:
            v = DE_UNITS.get(p) or DE_TEENS.get(p) or DE_TENS.get(p) or FR.get(p)
            if v is None:
                return None
            small += v
        seen = True
        prev = p
    return total + current + small if seen else None


def _is_number_word(w: str) -> bool:
    return w in FR or w in FR_HUNDRED or w in FR_THOUSAND or _split_de(w) is not None


def _small_only(parts: list[str]) -> bool:
    """True for a lone small number ('ein', 'zwei', 'deux'): only safe to convert before a currency word."""
    return all(p in DE_UNITS or p in FR or p in DE_AND for p in parts) and _value(parts) is not None \
        and _value(parts) < 10


CONNECTORS = DE_AND | {"et"}


def _bare(tok: str) -> str:
    return re.sub(r"[^\wß]", "", tok)


def _parts(word: str) -> list[str]:
    if word in FR or word in FR_HUNDRED or word in FR_THOUSAND:
        return [word]
    return _split_de(word) or [word]


def words_to_digits(text: str) -> str:
    """Replace runs of number words with digits. Expects folded lower-case text."""
    text = re.sub(r"\bpour\s?cent\b", "%", text)  # 'dix pour cent' must not become '10 100'
    tokens = re.split(r"(\s+|-)", text)  # keep separators so the text can be re-joined unchanged
    out: list[str] = []
    i = 0
    while i < len(tokens):
        word = _bare(tokens[i])
        if word and word not in CONNECTORS and _is_number_word(word):
            # A run: number words separated by spaces/hyphens, with 'und'/'et' allowed in between.
            run, last, j = [], i, i
            while j < len(tokens):
                sep, w = tokens[j].strip() in ("", "-"), _bare(tokens[j])
                if sep:
                    j += 1
                elif w in CONNECTORS:
                    j += 1  # only kept if another number follows
                elif w and _is_number_word(w):
                    run.extend(tokens[k] for k in range(last + 1, j) if _bare(tokens[k]) in CONNECTORS)
                    run.append(w)
                    last, j = j, j + 1
                else:
                    break
            parts = [p for w in run for p in _parts(_bare(w))]
            value = _value(parts)
            after = "".join(tokens[last + 1:])
            if value is not None and (not _small_only(parts) or re.match(r"\s*" + CURRENCY + r"(?!\w)", after)):
                trailing = re.sub(r"^[\wß]+", "", tokens[last])  # keep '300,' -> '300,'
                out.append(f"{value}{trailing}")
                i = last + 1
                continue
        out.append(tokens[i])
        i += 1
    return "".join(out)
