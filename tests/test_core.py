"""Unit tests for the trust layer.  Run:  pytest -q"""
from datetime import date

from reportsaathi.extract import Candidate, Document, Line, parse_line
from reportsaathi.explain import number_guard
from reportsaathi.trends import build
from reportsaathi.verify import check, verify


def doc(*texts):
    return Document("t", [Line(i + 1, 1, t) for i, t in enumerate(texts)], date(2025, 1, 1))


def cand(key, val, unit, line, lo=None, hi=None, quote=None, d=None):
    return Candidate(key, val, unit, lo, hi, line, quote or (d.line(line).text if d and d.line(line) else ""), "llm")


def test_parses_table_row_with_flag_before_unit():
    c = parse_line(Line(1, 1, "Haemoglobin 11.6 L g/dL 12.0 - 15.5"))
    assert (c.test_key, c.value_str, c.unit, c.ref_low, c.ref_high) == ("hb", "11.6", "g/dL", 12.0, 15.5)


def test_si_units_are_converted():
    d = doc("Glucose Fasting 6.9 mmol/L [3.9 - 5.6]")
    r, why = check(cand("fbs", "6.9", "mmol/L", 1, 3.9, 5.6, d=d), d)
    assert not why and abs(r.value - 124.2) < 0.01 and r.status == "high"


def test_blocks_value_not_on_line():
    d = doc("LDL-C 136 mg/dL < 100")
    _, why = check(cand("ldl", "163", "mg/dL", 1, d=d), d)
    assert any("not printed" in w for w in why)


def test_blocks_reading_the_reference_limit_as_the_value():
    d = doc("HbA1c : 7.1 % (Ref: < 5.7) H")
    _, why = check(cand("hba1c", "5.7", "%", 1, d=d), d)
    assert why


def test_blocks_test_name_hidden_inside_another_name():
    d = doc("HDL Cholesterol 45 mg/dL > 40")
    _, why = check(cand("tc", "45", "mg/dL", 1, d=d), d)
    assert any("not mentioned" in w for w in why)


def test_blocks_wrong_unit_and_impossible_values():
    d = doc("Creatinine 0.86 mg/dL 0.60 - 1.10")
    _, why = check(cand("creat", "0.86", "umol/L", 1, d=d), d)
    assert why
    d2 = doc("FBS 1040 mg/dL 70 - 100")
    _, why2 = check(cand("fbs", "1040", "mg/dL", 1, d=d2), d2)
    assert any("physiologically" in w for w in why2)


def test_blocks_nonexistent_line_and_conflicting_duplicate():
    d = doc("TSH 3.6 uIU/mL 0.4 - 4.0", "TSH 9.1 uIU/mL 0.4 - 4.0")
    assert check(cand("tsh", "3.6", "uIU/mL", 9, quote="x"), d)[0] is None
    v = verify([cand("tsh", "3.6", "uIU/mL", 1, d=d), cand("tsh", "9.1", "uIU/mL", 2, d=d)], d)
    assert len(v.results) == 1 and "conflicts" in v.rejections[0].reasons[0]


def test_early_warning_for_value_drifting_toward_limit():
    reports = []
    for i, (yr, val) in enumerate([(2023, 5.2), (2024, 5.35), (2025, 5.5), (2026, 5.6)]):
        d = doc(f"HbA1c {val} % < 5.7")
        reports.append((f"r{i}", date(yr, 3, 1), verify([cand("hba1c", str(val), "%", 1, d=d)], d).results))
    t = build(reports)["hba1c"]
    assert t.rising_streak == 3 and t.limit_side == "upper" and 0 < t.months_to_limit < 24


def test_number_guard():
    facts = {"results": [{"test": "LDL", "value": "136", "normal_range": "below 100"}]}
    assert number_guard("Your LDL is 136, above the 100 limit.", facts).ok
    assert not number_guard("Your LDL is 136, about 36% too high.", facts).ok
