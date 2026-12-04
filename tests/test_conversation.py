"""Multi-turn state: clarify -> answer (test cases 4 and 8), franchise already paid, follow-ups."""

import pytest

from css_voicebot.calculator import split_bill
from css_voicebot.conversation import Conversation, respond
from css_voicebot.intents import classify


def turns(*questions, lang="de"):
    conv = Conversation(lang=lang)
    return conv, [conv.decide(q) for q in questions]


def test_case8_vague_question_asks_for_bill_and_franchise():
    conv, (t,) = turns("Ich habe gerade eine Rechnung bekommen und möchte wissen, wie viel ich davon selber "
                       "zahlen muss. Können Sie mir sagen, was ich bezahlen muss?")
    assert t.intent.name == "clarify" and t.calc is None
    assert "Rechnungsbetrag" in t.ask and "Franchise" in t.ask


def test_case8_clarify_then_answer():
    conv, ts = turns(
        "Ich habe eine Rechnung bekommen. Was muss ich bezahlen?",
        "Die Rechnung ist 1000 Franken und meine Franchise 300",
    )
    # Real bill of the user's own: ask once how much of the franchise is already paid.
    assert ts[1].intent.name == "clarify" and "schon an die Franchise bezahlt" in ts[1].ask
    t = conv.decide("Noch nichts bezahlt")
    assert t.intent.name == "calculate"
    assert (t.calc.patient_total, t.calc.insurer_total) == (370, 630)
    assert not t.notes  # "nothing paid" was said, not assumed


def test_case4_french_bill_then_franchise_then_used():
    conv, ts = turns(
        "J'ai reçu une facture de médecin de 200 francs. Je ne sais pas exactement combien de ma franchise "
        "il me reste. Dois-je payer ces 200 francs entièrement moi-même ?",
        "300 francs",
        "150",
        lang="fr",
    )
    assert ts[0].intent.name == "clarify" and ts[0].ask == "Quel est le montant de votre franchise ?"
    assert ts[1].intent.name == "clarify" and "déjà payé" in ts[1].ask
    t = ts[2]
    assert t.intent.name == "calculate"
    # 150 of 300 already paid: 150 franchise left, then 10 % of the remaining 50.
    assert (t.calc.patient_total, t.calc.insurer_total) == (155, 45)


def test_dont_know_used_assumes_zero_and_says_so():
    conv, ts = turns("Ich habe eine Rechnung über 200 Franken. Muss ich die selber bezahlen?", "300", "weiss nicht")
    t = ts[2]
    assert t.intent.name == "calculate" and t.calc.patient_total == 200
    assert t.notes and "Annahme" in t.notes[0]


def test_codex_gap1_franchise_already_paid_gives_100():
    conv, (t,) = turns("Meine Franchise ist 300 Franken und bereits vollständig bezahlt. "
                       "Die Rechnung beträgt 1000 Franken. Wie viel muss ich bezahlen?")
    assert t.intent.name == "calculate"
    assert (t.calc.patient_total, t.calc.insurer_total) == (100, 900)


def test_exhausted_before_amounts_are_known():
    conv, ts = turns("Meine Franchise habe ich dieses Jahr bereits erreicht. Was muss ich bei der nächsten "
                     "Rechnung zahlen?", "Die Rechnung ist 500 Franken, Franchise 2500")
    t = ts[1]
    assert t.intent.name == "calculate" and t.calc.patient_total == 50


def test_already_paid_amount():
    conv, (t,) = turns("Franchise 1000, ich habe schon 600 Franken bezahlt. Die Rechnung ist 800 Franken, "
                       "wie viel zahle ich?")
    assert t.calc.franchise_part == 400 and t.calc.selbstbehalt_part == 40


def test_follow_up_changes_bill_and_keeps_franchise():
    conv, ts = turns(
        "Nehmen wir an, meine Franchise beträgt 300 Franken und ich bekomme eine Rechnung über 1000 Franken. "
        "Wie viel zahle ich?",
        "Und wenn die Rechnung 2000 Franken wäre?",
    )
    assert ts[0].calc.patient_total == 370
    assert ts[1].intent.name == "calculate"
    assert (ts[1].calc.patient_total, ts[1].calc.insurer_total) == (470, 1530)
    assert "Nehmen wir an" in ts[1].search  # retrieval keeps the topic of the conversation


def test_hypothetical_calculation_does_not_ask_for_used():
    conv, (t,) = turns("Franchise 300, Rechnung 1000 Franken, was zahle ich?")
    assert t.intent.name == "calculate" and t.ask is None
    assert t.notes  # but the assumption "nothing paid yet" is stated


def test_child_cap():
    conv, (t,) = turns("Für mein Kind: Franchise 0, Rechnung 10000 Franken. Wie viel zahle ich?")
    assert conv.slots.person == "child" and t.calc.selbstbehalt_part == 350


def test_new_topic_clears_pending_question():
    conv, ts = turns("Ich habe eine Rechnung, was muss ich zahlen?", "Was ist eigentlich der Selbstbehalt?")
    assert ts[1].intent.name == "explain" and conv.pending is None


def test_safety_turns_are_not_stored():
    conv = Conversation()
    t = conv.decide("Können Sie meine letzte Rechnung nachschauen? Meine Versichertennummer ist 123456")
    assert t.intent.name == "refer_personal_data"
    conv.remember("Versichertennummer 123456", "…", t.intent.name)
    assert conv.history == [] and conv.slots.bill is None


def test_recommendation_stays_guardrail_in_chat():
    conv, ts = turns("Franchise 300, Rechnung 1000", "Welche Franchise empfehlen Sie mir?")
    assert ts[1].intent.name == "guardrail_recommendation" and ts[1].calc is None


def test_history_is_bounded():
    conv = Conversation()
    for i in range(10):
        conv.remember(f"q{i}", f"a{i}", "explain")
    assert len(conv.history) == 6 and conv.history[-1]["content"] == "a9"


def test_offline_respond_end_to_end(monkeypatch):
    from css_voicebot.config import settings

    monkeypatch.setattr(type(settings), "llm_configured", property(lambda self: False), raising=False)
    conv = Conversation()
    a1 = respond(conv, "Ich habe eine Rechnung über 1000 Franken bekommen. Muss ich die selber bezahlen?")
    assert a1.intent == "clarify" and "Wie hoch ist Ihre Franchise?" in a1.text
    a2 = respond(conv, "300 Franken")
    assert a2.intent == "clarify"
    a3 = respond(conv, "noch nichts bezahlt")
    assert a3.intent == "calculate" and "370.00" in a3.text
    assert len(conv.history) == 6


# Router fixes found in CODEX-002.
@pytest.mark.parametrize("q", ["Ich habe eine Rechnung bekommen. Muss ich die selber bezahlen?",
                               "Muss ich das selbst zahlen?"])
def test_paraphrase_routes_to_clarify(q):
    assert classify(q).name == "clarify"


def test_equal_franchise_and_bill_calculates():
    i = classify("Meine Franchise ist 300 Franken und die Rechnung 300 Franken. Was zahle ich?")
    assert (i.name, i.franchise, i.bill) == ("calculate", 300, 300)


def test_capped_steps_name_nominal_and_due_amount():
    steps = " ".join(split_bill(10300, 300, selbstbehalt_paid_before=650).steps())
    assert "wären CHF 1'000.00" in steps and "nur noch CHF 50.00" in steps


def test_amount_without_keyword_fills_the_slot_we_asked_for():
    conv, ts = turns("Ich habe eine Rechnung bekommen. Was muss ich zahlen?", "1000 Franken und Franchise 300")
    assert (conv.slots.bill, conv.slots.franchise) == (1000, 300)
    assert ts[1].intent.name == "clarify" and conv.pending == "used"


def test_ui_language_is_used_unless_the_question_is_clearly_another(monkeypatch):
    from css_voicebot.config import settings

    monkeypatch.setattr(type(settings), "llm_configured", property(lambda self: False), raising=False)
    conv = Conversation()
    respond(conv, "Franchise 300, Rechnung 1000", ui_lang="it")  # no function words: the window's language
    assert conv.lang == "it"
    conv = Conversation()
    respond(conv, "What is the difference between the deductible and the Selbstbehalt?", ui_lang="de")
    assert conv.lang == "en"


def test_english_student_question_is_answered_in_english(monkeypatch):
    # Reported in the demo: a spoken English question came back in German ("i" counted as German).
    from css_voicebot.config import settings

    monkeypatch.setattr(type(settings), "llm_configured", property(lambda self: False), raising=False)
    from css_voicebot.conversation import Conversation, respond_stream
    from css_voicebot.pipeline import detect_langs

    q = ("And, uh, um, I am a student in Italy. Can I get the health insurance in Switzerland, "
         "and is there a discount if I'm a student in Switzerland?")
    assert detect_langs(q)[0] == "en"
    for ui in (None, "en", "de"):
        conv = Conversation()
        next(respond_stream(conv, q, ui_lang=ui), None)
        assert conv.lang == "en", ui
    conv = Conversation()
    next(respond_stream(conv, "Was ist der Selbstbehalt?", ui_lang="en"), None)
    assert conv.lang == "de"
