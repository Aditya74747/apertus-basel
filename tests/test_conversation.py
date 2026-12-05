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


def test_identifier_like_numeric_follow_up_is_handed_over_without_state_change(monkeypatch):
    from css_voicebot import guardrails, pipeline

    conv = Conversation()
    conv.pending = "bill"
    conv.slots.franchise = 300
    conv.topic = "synthetic insurance example"
    monkeypatch.setattr(guardrails, "_ask_model", lambda q: pytest.fail("identifier reached classifier"))
    monkeypatch.setattr(pipeline, "index", lambda: pytest.fail("identifier reached retrieval"))

    answer = respond(conv, "7561234567897")

    assert answer.intent == "refer_personal_data"
    assert conv.pending == "bill" and conv.slots.bill is None
    assert conv.history == []


@pytest.mark.parametrize("slot, value", [
    ("franchise", "30000"),
    ("used", "1000"),
    ("bill", "1000001"),
])
def test_out_of_range_numeric_follow_up_is_rejected_locally(slot, value):
    conv = Conversation()
    conv.pending = slot
    conv.slots.franchise = 300 if slot != "franchise" else None
    conv.slots.bill = 1000 if slot != "bill" else None

    turn = conv.decide(value)

    assert turn.fixed_response
    assert conv.pending == slot
    slot_name = "franchise_used_before" if slot == "used" else slot
    assert getattr(conv.slots, slot_name) is None


def test_invalid_numeric_follow_up_uses_fixed_response_without_model_or_retrieval(monkeypatch):
    from css_voicebot import guardrails, pipeline

    conv = Conversation()
    conv.pending = "franchise"
    conv.slots.bill = 1000
    monkeypatch.setattr(guardrails, "_ask_model", lambda q: pytest.fail("invalid answer reached classifier"))
    monkeypatch.setattr(pipeline, "index", lambda: pytest.fail("invalid answer reached retrieval"))

    answer = respond(conv, "30000")

    assert answer.intent == "clarify" and "plausiblen Betrag" in answer.text
    assert conv.pending == "franchise" and conv.slots.franchise is None


def test_other_named_amount_while_waiting_is_kept_and_the_missing_one_asked_again():
    """Asked for the bill, the user names the franchise: keep it (smoother) and still ask for the bill."""
    conv = Conversation()
    conv.pending = "bill"

    turn = conv.decide("Franchise 300")

    assert turn.intent.name == "clarify" and conv.slots.franchise == 300
    assert conv.pending == "bill" and "Rechnungsbetrag" in turn.ask


def test_new_bill_while_waiting_for_already_paid_recalculates():
    """"Und wenn die Rechnung 2000 wäre?" while we wait for the amount already paid."""
    conv = Conversation()
    conv.slots.franchise, conv.slots.bill = 300, 1000
    conv.pending, conv.asked_used, conv.own_bill = "used", True, True

    turn = conv.decide("Und wenn die Rechnung 2000 wäre?")

    assert turn.intent.name == "calculate"
    assert (turn.calc.patient_total, turn.calc.insurer_total) == (470, 1530)


def test_valid_numeric_follow_up_still_calculates_exactly():
    conv = Conversation()
    conv.pending = "bill"
    conv.slots.franchise = 300

    turn = conv.decide("1000")

    assert turn.intent.name == "calculate"
    assert (turn.calc.patient_total, turn.calc.insurer_total) == (370, 630)


def test_currency_formatted_maximum_bill_is_accepted_as_numeric_follow_up():
    conv = Conversation()
    conv.pending = "bill"
    conv.slots.franchise = 300

    turn = conv.decide("CHF 1'000'000.00")

    assert conv.slots.bill == 1_000_000
    assert turn.intent.name == "calculate"
    assert turn.calc.patient_total == 1000


@pytest.mark.parametrize("tier", [300, 500, 1000, 1500, 2000, 2500])
def test_adult_franchise_follow_up_accepts_supported_tiers(tier):
    conv = Conversation()
    conv.pending = "franchise"
    conv.slots.bill = 1000

    turn = conv.decide(str(tier))

    assert conv.slots.franchise == tier
    assert turn.intent.name == "calculate"


@pytest.mark.parametrize("tier", [0, 100, 200, 300, 400, 500, 600])
def test_child_franchise_follow_up_accepts_supported_tiers(tier):
    conv = Conversation()
    conv.pending = "franchise"
    conv.slots.bill = 1000
    conv.slots.person = "child"

    turn = conv.decide(str(tier))

    assert conv.slots.franchise == tier
    assert turn.intent.name == "calculate"


@pytest.mark.parametrize(("person", "tier", "valid_tiers"), [
    ("adult", 0, "300, 500, 1000, 1500, 2000, 2500"),
    ("adult", 400, "300, 500, 1000, 1500, 2000, 2500"),
    ("child", 700, "0, 100, 200, 300, 400, 500, 600"),
])
def test_unsupported_franchise_tier_stays_pending_and_shows_supported_values(person, tier, valid_tiers):
    conv = Conversation()
    conv.pending = "franchise"
    conv.slots.bill = 1000
    conv.slots.person = person

    turn = conv.decide(str(tier))

    assert turn.fixed_response
    assert valid_tiers in turn.fixed_response
    assert conv.pending == "franchise"
    assert conv.slots.franchise is None


def test_picked_language_is_the_answer_language(monkeypatch):
    from css_voicebot.config import settings

    monkeypatch.setattr(type(settings), "llm_configured", property(lambda self: False), raising=False)
    conv = Conversation()
    respond(conv, "Franchise 300, Rechnung 1000", ui_lang="it")  # no function words: the window's language
    assert conv.lang == "it"
    conv = Conversation()
    respond(conv, "What is the difference between the deductible and the Selbstbehalt?", ui_lang="de")
    assert conv.lang == "de"   # the picked language is the answer language, whatever the question's
    conv = Conversation()
    respond(conv, "What is the difference between the deductible and the Selbstbehalt?")
    assert conv.lang == "en"   # nothing picked: the answer follows the question


def test_english_student_question_is_answered_in_english(monkeypatch):
    # Reported in the demo: a spoken English question came back in German ("i" counted as German).
    from css_voicebot.config import settings

    monkeypatch.setattr(type(settings), "llm_configured", property(lambda self: False), raising=False)
    from css_voicebot.conversation import Conversation, respond_stream
    from css_voicebot.pipeline import detect_langs

    q = ("And, uh, um, I am a student in Italy. Can I get the health insurance in Switzerland, "
         "and is there a discount if I'm a student in Switzerland?")
    assert detect_langs(q)[0] == "en"
    for ui, want in ((None, "en"), ("en", "en"), ("de", "de"), ("it", "it")):
        conv = Conversation()
        next(respond_stream(conv, q, ui_lang=ui), None)
        assert conv.lang == want, ui
    conv = Conversation()
    next(respond_stream(conv, "Was ist der Selbstbehalt?", ui_lang="en"), None)
    assert conv.lang == "en"   # asked in German, English picked: answered in English


def test_bill_without_franchise_asks_instead_of_assuming():
    """The model once assumed a CHF 300 franchise for 'I got a bill of 800 francs' (2026-12-05)."""
    conv, ts = turns("Ich habe eine Rechnung von 800 Franken bekommen und bin echt gestresst, ich verstehe das alles nicht.")
    assert ts[0].intent.name == "clarify" and ts[0].calc is None and ts[0].ask


def test_kid_mode_reaches_the_prompt():
    from css_voicebot.pipeline import build_messages
    from css_voicebot.intents import Intent
    msgs = build_messages("Was ist die Franchise?", Intent("explain"), [], None, "en", kids=True)
    assert "KINDERMODUS" in msgs[0]["content"] and "Kid mode" in msgs[-1]["content"]
    assert "KINDERMODUS" not in build_messages("Was ist die Franchise?", Intent("explain"), [], None, "en")[0]["content"]


def test_invented_name_is_removed():
    from css_voicebot.pipeline import drop_invented_name
    question = "Was ist der Unterschied zwischen Franchise und Selbstbehalt?"
    out = drop_invented_name("Hallo Clarice, ich verstehe. Die Franchise zahlen Sie zuerst selbst.", question)
    assert "Clarice" not in out
    assert out.startswith("ich verstehe")
    kept = drop_invented_name("Hallo Anna, die Franchise zahlen Sie zuerst.", "Ich heisse Anna")
    assert kept.startswith("Hallo Anna")
    from css_voicebot.pipeline import speak_trim
    lecture = (
        "La franchigia è l'importo che paghi per primo ogni anno. "
        "Poi paghi il 10 percento, al massimo 700 franchi. "
        "Hausarzt, HMO e Telmed abbassano solo il premio mensile e non cambiano questi importi. "
        "Per calcolare il tuo caso indicami la franchigia e il totale della fattura, per esempio 1500 franchi. "
        "Vuoi un esempio con i tuoi numeri?"
    )
    out = speak_trim(lecture, limit=30)
    assert "Hausarzt" not in out
    assert out.endswith("Vuoi un esempio con i tuoi numeri?")
    from css_voicebot.pipeline import kids_trim
    short = "Du zahlst zuerst die Franchise. Danach 10 Prozent."
    assert kids_trim(short) == short
    long = " ".join(["Das ist ein ganz normaler Satz mit genau zehn Wörtern drin."] * 12) + " Wie hoch ist deine Franchise?"
    out = kids_trim(long)
    assert len(out.split()) <= 80 and out.endswith("Wie hoch ist deine Franchise?")


def test_voice_eval_routing_cases():
    from css_voicebot.intents import classify

    # misheard bill word, but a franchise and one other franc amount: calculate in code
    i = classify("Zum Beispiel, wenn Technik 600 Franken ist und Franchise 300, was zahle ich da selber?")
    assert (i.name, i.bill, i.franchise) == ("calculate", 600.0, 300.0)
    # "bin uf 700 Franke cho" is an amount reached so far, not a bill
    assert classify("Mi Franchise isch 1.000 Franke und ich bi da Monat scho uf 700 Franke cho. "
                    "Wie viu muss ich no zahle?").bill is None
    assert classify("Sollte ich nächschd Jahr a höschere Franchise neh?").name == "guardrail_recommendation"
    assert classify("Est-ce que je devrais choisir une franchise plus élevée ?").name == "guardrail_recommendation"
    assert classify("Gibt es eine Obergrenze, wie viel ich im Jahr maximal zahlen muss?").name == "explain"
    assert classify("Ich habe eine Rechnung bekommen, was muss ich zahlen?").name == "clarify"


def test_assistant_never_speaks_as_the_insurer():
    from css_voicebot.pipeline import insurer_voice

    assert insurer_voice("Danach übernehmen wir 90 %.", "de") == "Danach übernimmt die Krankenkasse 90 %."
    assert insurer_voice("Ensuite nous remboursons 90 %.", "fr") == "Ensuite la caisse rembourse 90 %."


def test_missing_total_is_added_from_the_calculator():
    from css_voicebot.calculator import split_bill
    from css_voicebot.pipeline import with_totals

    calc = split_bill(1000, 300)
    text = "Sie zahlen 300 Franken Franchise und 70 Franken Selbstbehalt. Die Versicherung zahlt 630 Franken."
    assert with_totals(text, calc, "de").endswith("Insgesamt zahlen Sie CHF 370.00, die Krankenkasse übernimmt CHF 630.00.")
    full = "Insgesamt zahlen Sie 370 Franken, die Krankenkasse 630 Franken."
    assert with_totals(full, calc, "de") == full


def test_neutral_answer_with_a_judgement_is_regenerated_then_replaced(monkeypatch):
    from css_voicebot import pipeline
    from css_voicebot.pipeline import NEUTRAL_RECOMMENDATION, Answer, _neutral

    a = Answer(question="Lohnt sich Franchise 2500?", intent="guardrail_recommendation", lang="de", text="")
    monkeypatch.setattr(pipeline.llm, "chat", lambda *args, **kw: "Das ist meist nicht sinnvoll.")
    msgs = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]
    assert _neutral(a, msgs, "Bei einem Arztbesuch lohnt sich das nicht.") == NEUTRAL_RECOMMENDATION["de"]
    neutral = "Eine höhere Franchise senkt die Prämie, dafür zahlen Sie im Krankheitsfall mehr selbst."
    assert _neutral(a, msgs, neutral) == neutral
