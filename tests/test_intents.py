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


def test_short_form():
    i = classify("Franchise 300, Rechnung 1000 Franken")
    assert (i.name, i.franchise, i.bill) == ("calculate", 300, 1000)
