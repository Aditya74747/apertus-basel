import json
from pathlib import Path

import pytest

from css_voicebot.intents import classify

CASES = [json.loads(l) for l in (Path(__file__).parents[1] / "eval" / "test_questions.jsonl").open(encoding="utf-8")]


@pytest.mark.parametrize("case", CASES, ids=lambda c: f"q{c['id']:02d}-{c['intent']}")
def test_intent_of_challenge_question(case):
    assert classify(case["question"]).name == case["intent"]


def test_extracts_amounts_from_question_2():
    i = classify(CASES[1]["question"])
    assert (i.franchise, i.bill) == (300, 1000)


@pytest.mark.parametrize("text,franchise,bill", [
    # ElevenLabs Scribe writes thousands with a dot (seen on test question 2)
    ("mein Franchise ist 300 Franken und ich bekomme eine Doktorrechnung von 1.000 Franken", 300, 1000),
    ("Rechnung über 1’000 Franken und meine Franchise 300 Franken", 300, 1000),
    ("Rechnung über 1,000 Franken, Franchise 2.500 Franken", 2500, 1000),
    ("Rechnung über 1 200 Franken, Franchise 500", 500, 1200),
    ("Rechnung über 1000.50 Franken, Franchise 300", 300, 1000.5),
])
def test_amount_formats(text, franchise, bill):
    i = classify(text)
    assert (i.name, i.franchise, i.bill) == ("calculate", franchise, bill)


def test_short_form():
    i = classify("Franchise 300, Rechnung 1000 Franken")
    assert (i.name, i.franchise, i.bill) == ("calculate", 300, 1000)
