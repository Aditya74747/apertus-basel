from css_voicebot.calculator import split_bill


def test_question_2_and_9_example():
    # data_description.md: CHF 300 Franchise + CHF 70 Selbstbehalt = CHF 370
    s = split_bill(1000, franchise=300)
    assert (s.franchise_part, s.selbstbehalt_part, s.patient_total, s.insurer_total) == (300, 70, 370, 630)


def test_sample_bill_anna():
    lines = [("Konsultation", 180), ("Laboruntersuchung", 420), ("Röntgenaufnahme", 600)]
    s = split_bill(lines, franchise=500)
    assert [(l.franchise, l.selbstbehalt, l.insurer) for l in s.lines] == [
        (180, 0, 0), (320, 10, 90), (0, 60, 540)
    ]
    assert (s.patient_total, s.insurer_total) == (570, 630)


def test_sample_bill_lea_within_franchise():
    s = split_bill([("Konsultation", 180), ("Labor", 420), ("Röntgen", 600)], franchise=2500)
    assert (s.franchise_part, s.selbstbehalt_part, s.insurer_total) == (1200, 0, 0)


def test_franchise_already_used_and_annual_cap():
    s = split_bill(10_000, franchise=300, franchise_used_before=300, selbstbehalt_paid_before=650)
    assert s.franchise_part == 0
    assert s.selbstbehalt_part == 50  # only CHF 50 left until the CHF 700 cap
    assert s.insurer_total == 9950


def test_child_cap():
    s = split_bill(10_000, franchise=0, person="child")
    assert s.selbstbehalt_part == 350
