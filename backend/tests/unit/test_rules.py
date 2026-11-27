from cdc_harness.config import load_config
from cdc_harness.rules.engine import CdcRules, max_of_sets, patient_candidates


def rules():
    cfg = load_config()
    return CdcRules.load(cfg.path(cfg["rules"]))


def g(treatments, organ_count=None, death=False, icu=False):
    return rules().grade_complication(treatments, organ_count, death, icu)


def test_simple_grades():
    assert g([("grade1_drug", "not_applicable")]).candidates == ["I"]
    assert g([("bedside_procedure", "not_applicable")]).candidates == ["I"]
    assert g([("other_drug", "not_applicable")]).candidates == ["II"]
    assert g([("transfusion", "not_applicable"), ("grade1_drug", "not_applicable")]).candidates == ["II"]
    assert g([("parenteral_nutrition", "not_applicable")]).candidates == ["II"]
    assert g([]).candidates == ["I"]  # verified complication without treatment


def test_interventions_by_anesthesia():
    assert g([("intervention_surgical", "general")]).candidates == ["IIIb"]
    assert g([("intervention_radiological", "local")]).candidates == ["IIIa"]
    res = g([("intervention_radiological", "unknown")])
    assert res.candidates == ["IIIa", "IIIb"] and "ANESTHESIA_UNKNOWN" in res.flags
    # override tuned on train labels: urgent endoscopy -> IIIa, warning kept
    res = g([("intervention_endoscopic", "unknown")])
    assert res.candidates == ["IIIa"] and "ANESTHESIA_UNKNOWN" in res.flags


def test_icu_and_death():
    assert g([("icu_management", "not_applicable")], organ_count=1).candidates == ["IVa"]
    assert g([("icu_management", "not_applicable")], organ_count=3).candidates == ["IVb"]
    res = g([("icu_management", "not_applicable")], organ_count=None)
    assert res.candidates == ["IVa", "IVb"] and "ORGAN_COUNT_UNKNOWN" in res.flags
    assert g([("other_drug", "not_applicable")], organ_count=2, icu=True).candidates == ["IVb"]
    assert g([("grade1_drug", "not_applicable")], death=True).candidates == ["V"]


def test_max_of_sets():
    assert max_of_sets([["II"], ["IIIa", "IIIb"]]) == ["IIIa", "IIIb"]
    assert max_of_sets([["IIIb"], ["IIIa", "IIIb"]]) == ["IIIb"]
    assert max_of_sets([["IVa", "IVb"], ["IIIa", "IIIb"]]) == ["IVa", "IVb"]
    assert max_of_sets([["I"], ["II"]]) == ["II"]
    assert patient_candidates([]) == ["none"]
