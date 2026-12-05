from css_voicebot import guardrails, llm, pipeline
from css_voicebot.config import settings

Q = "Franchise 300, Rechnung 1000 Franken. Was zahle ich?"


def _live(monkeypatch, order, verdict_for_output="ok", question_verdict="ok"):
    monkeypatch.setattr(type(settings), "llm_configured", property(lambda self: True))
    monkeypatch.setattr(guardrails, "_ask_model", lambda t: question_verdict)
    monkeypatch.setattr(guardrails, "check_answer", lambda t: verdict_for_output)

    def stream(messages, **kw):
        order.append("model")
        yield "MODELLTEXT"

    monkeypatch.setattr(llm, "stream", stream)


def test_calculation_card_comes_before_model_and_has_no_model_text(monkeypatch):
    order = []
    _live(monkeypatch, order)
    it = pipeline.answer_stream(Q)
    first = next(it)
    assert order == [] and first.text == "" and first.calculation.patient_total == 370
    assert list(it)[-1].text.startswith("MODELLTEXT")  # + totals line when the model left them out


def test_rejected_input_shows_no_card(monkeypatch):
    # "off_topic" for a clear franchise question is overruled since the "Francis" fix (team main PR #7),
    # so a rejection that still stands is used here.
    order = []
    _live(monkeypatch, order, question_verdict="medical")
    out = list(pipeline.answer_stream(Q))
    assert len(out) == 1 and out[0].calculation is None and order == []


def test_rejected_output_never_shows_model_text(monkeypatch):
    _live(monkeypatch, [], verdict_for_output="off_topic")
    out = list(pipeline.answer_stream(Q))
    assert all("MODELLTEXT" not in a.text for a in out)
