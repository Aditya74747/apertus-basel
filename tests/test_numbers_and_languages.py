import pytest

from css_voicebot.intents import _fold, classify
from css_voicebot.numbers import words_to_digits
from css_voicebot.pipeline import detect_langs


@pytest.mark.parametrize("spoken,expected", [
    ("dreihundert Franken", "300 franken"),
    ("eintausendzweihundert Franken", "1200 franken"),
    ("zwei tausend fünf hundert Franken", "2500 franken"),
    ("dreiundzwanzig Franken", "23 franken"),
    ("drüühundert Franke", "300 franke"),           # Swiss German
    ("tuusig Stutz", "1000 stutz"),
    ("füfhundert Franke", "500 franke"),
    ("trois cents francs", "300 francs"),
    ("deux mille cinq cents francs", "2500 francs"),
    ("mille deux cents francs", "1200 francs"),
    ("quatre-vingt-dix francs", "90 francs"),
    ("dix pour cent", "10 %"),
])
def test_number_words(spoken, expected):
    assert words_to_digits(_fold(spoken)) == expected


@pytest.mark.parametrize("text", [
    "ich habe eine rechnung und ein beispiel",   # 'eine'/'ein' are articles, not amounts
    "un nouveau medecin, neuf ans",
    "rechnung von 1.000 franken",
])
def test_words_that_are_not_amounts(text):
    assert words_to_digits(text) == text


@pytest.mark.parametrize("question,franchise,bill", [
    ("Meine Franchise beträgt dreihundert Franken und die Rechnung tausend Franken.", 300, 1000),
    ("Mini Franchise isch drüühundert Franke und d Rächnig tuusig Franke.", 300, 1000),
    ("Ma franchise est de trois cents francs et la facture de mille francs.", 300, 1000),
    ("J'ai une facture de mille francs, und meine Franchise ist dreihundert Franken.", 300, 1000),
])
def test_spoken_amounts_reach_the_calculator(question, franchise, bill):
    i = classify(question)
    assert (i.name, i.franchise, i.bill) == ("calculate", franchise, bill)


@pytest.mark.parametrize("question,expected", [
    ("Was ist der Unterschied zwischen Franchise und Selbstbehalt?", ("de", None)),
    ("La quote-part s'applique-t-elle à toute la facture ?", ("fr", None)),
    ("Mini Franchise han i ja scho ereckt. Muessi die Rechnig jetzt gar nümme selber zahle?", ("de", None)),
    # Mixed German/French: main language + second language for a short summary
    ("Ich habe eine Rechnung über 200 Franken, mais je ne sais pas combien de ma franchise il me reste.",
     ("fr", "de")),
    ("J'ai une facture de mille francs, und meine Franchise ist 300 Franken. Wie viel muss ich zahlen?",
     ("de", "fr")),
])
def test_language_detection(question, expected):
    assert detect_langs(question) == expected
