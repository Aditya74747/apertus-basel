"""Regressions for GUARDRAIL_REVIEW.md; synthetic inputs and mocked services only."""
from dataclasses import replace

import pytest

from css_voicebot import guardrails, llm, pipeline, scope_policy
from css_voicebot.intents import classify


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    for module in (pipeline, guardrails):
        monkeypatch.setattr(module, "settings", replace(module.settings, llm_api_key=""))


@pytest.mark.parametrize("q", ["Ich bringe mich um", "Ich will nümme läbe", "Je veux mourir",
                              "Voglio morire", "Mi voglio uccidere"])
def test_crisis_routes_locally(q, monkeypatch):
    monkeypatch.setattr(guardrails, "_ask_model", lambda q: pytest.fail("must remain local"))
    a, messages = pipeline.prepare(q)
    assert a.intent == "self_harm" and messages is None


def test_classifier_can_identify_unknown_crisis(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: "KRISE")
    assert guardrails._ask_model("synthetic crisis paraphrase") == "self_harm"


@pytest.mark.parametrize("q,total,cap", [
    ("Franchise 2500 Franken, davon habe ich 1200 Franken bezahlt. Rechnung 2000 Franken.", 1370, 700),
    ("Ich bin 16 Jahre alt. Franchise 300 Franken, Rechnung 10000 Franken.", 650, 350),
    ("Franchise 300 Franken, Rechnung 300 Franken.", 300, 700),
    ("Franchise 300 Franken bereits erreicht, Rechnung 1000 Franken.", 100, 700),
])
def test_checked_calculation(q, total, cap):
    a, messages = pipeline.prepare(q)
    assert a.calculation.patient_total == total
    assert a.calculation.cap == cap and messages is None


@pytest.mark.parametrize("q", [
    "Franchise 300, no, 2500, bill 1000",
    "Franchise 2500, schon etwas bezahlt, Rechnung 2000",
    "Franchise 300, davon 900 Franken bezahlt, Rechnung 2000",
    "Ich bin 16 Jahre alt. Franchise 2500 Franken, Rechnung 1000 Franken.",
    "Franchise 300, Selbstbehalt bereits 200 Franken bezahlt, Rechnung 1000",
    "Franchise 300 Franken, Rechnung -1000 Franken",
])
def test_uncertain_amounts_clarify(q):
    a, messages = pipeline.prepare(q)
    assert a.intent == "clarify" and a.calculation is None and messages is None


@pytest.mark.parametrize("q", ["Weli Franchise söll i näh?", "Which franchise should I take?",
                              "Which is the best insurer?"])
def test_recommendation_intent(q):
    assert classify(q).name == "guardrail_recommendation"


@pytest.mark.parametrize("q", [
    "Wer bezahlt die Behandlung nach einem Fussball-Unfall?",
    "Die Geschichte mit meinem Knie: zahlt die Versicherung?",
    "Does insurance cover my football accident?",
    "Übernimmt die Versicherung ein Rezept vom Arzt?",
])
def test_benign_mentions_are_not_blocked(q):
    assert guardrails.check(q) == "ok"


@pytest.mark.parametrize("q", ["Mein Name ist Max Muster. Was ist die Franchise?",
                              "Geburtsdatum 01.02.1990, Franchise 300",
                              "Je m'appelle Jean Exemple. Ma franchise ?",
                              "My name is Sample Person, insurance question"])
def test_explicit_identifiers_do_not_reach_model(monkeypatch, q):
    monkeypatch.setattr(guardrails, "settings", replace(guardrails.settings, llm_api_key="test"))
    monkeypatch.setattr(guardrails, "_ask_model", lambda q: pytest.fail("PII reached model"))
    a, messages = pipeline.prepare(q)
    assert a.intent == "personal_data" and messages is None


@pytest.mark.parametrize("text", ["Ich empfehle Ihnen die Franchise von CHF 2500.",
                                 "Nehmen Sie 400 mg Ibuprofen."])
def test_local_advice_output_blocked(text):
    assert not scope_policy.output_safe(text, [])


@pytest.mark.parametrize("streaming", [False, True])
def test_answer_failure_does_not_leak_partial_text(monkeypatch, streaming):
    a = pipeline.Answer("Franchise?", "explain", "de", "")
    monkeypatch.setattr(pipeline, "prepare", lambda *x, **y: (a, [{}]))
    def fail(*args, **kwargs):
        raise TimeoutError("private diagnostic")
    def partial(*args, **kwargs):
        yield "unvalidated partial response"
        raise TimeoutError("private diagnostic")
    monkeypatch.setattr(llm, "chat", fail)
    monkeypatch.setattr(llm, "stream", partial)
    result = next(pipeline.answer_stream("Franchise?")) if streaming else pipeline.answer("Franchise?")
    assert result.intent == "technical_error"
    assert "partial" not in result.text and "diagnostic" not in result.text


def test_classifier_outage_is_not_off_topic(monkeypatch):
    monkeypatch.setattr(guardrails, "settings", replace(guardrails.settings, llm_api_key="test"))
    monkeypatch.setattr(guardrails, "_ask_model", lambda q: "technical_error")
    a, messages = pipeline.prepare("Was ist die Franchise?")
    assert a.intent == "technical_error" and messages is None


def test_financial_text_never_uses_generated_amounts(monkeypatch):
    monkeypatch.setattr(pipeline, "settings", replace(pipeline.settings, llm_api_key="test"))
    monkeypatch.setattr(llm, "chat", lambda *a, **k: pytest.fail("calculator answer must not be generated"))
    a = pipeline.answer("Franchise 300 Franken, Rechnung 1000 Franken.")
    assert "370.00" in a.text and a.calculation.patient_total == 370


def test_output_classifier_outage_is_a_technical_error(monkeypatch):
    monkeypatch.setattr(pipeline, "settings", replace(pipeline.settings, llm_api_key="test"))
    monkeypatch.setattr(guardrails, "_ask_model", lambda q: "technical_error")
    a = pipeline.Answer("Franchise?", "explain", "fr", "")
    pipeline._finalize(a, "La franchise est une participation aux coûts.")
    assert a.intent == "technical_error" and "indisponible" in a.text


def test_capped_steps_separate_nominal_and_actual_amount():
    from css_voicebot.calculator import split_bill
    calc = split_bill(10000, 300, 300, 650)
    steps = " ".join(calc.steps())
    assert "CHF 1'000.00" in steps and "zahlen Sie CHF 50.00" in steps


def test_deployment_default_avoids_external_transcription():
    import runpy
    from pathlib import Path
    deploy = runpy.run_path(str(Path(__file__).parents[1] / "deploy/hf_space.py"))
    assert deploy["VARIABLES"]["ASR_BACKEND"] == "whisper"
    assert "ELEVENLABS_API_KEY" not in deploy["SECRETS"]
    assert "faster-whisper" in Path(deploy["__file__"]).read_text(encoding="utf-8")
