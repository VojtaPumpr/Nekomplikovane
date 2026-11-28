from cdc_harness.config import load_config
from cdc_harness.rules.engine import CdcRules, max_of_sets, patient_candidates


def rules(version="cdc_v1"):
    cfg = load_config()
    return CdcRules.load(cfg.path(f"rules/{version}.yaml"))


def g(treatments, organ_count=None, death=False, icu=False, version="cdc_v1"):
    return rules(version).grade_complication(treatments, organ_count, death, icu)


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


def test_v2_icu_requires_organ_dysfunction():
    v2 = "cdc_v2"
    # dev run v1: relaparotomy in CA + "Pobyt: JIP" (no organ failure) must stay IIIb
    res = g([("intervention_surgical", "general")], organ_count=None, icu=True, version=v2)
    assert res.candidates == ["IIIb"] and "ICU_WITHOUT_ORGAN_DYSFUNCTION" in res.flags
    res = g([("intervention_radiological", "local")], organ_count=0, icu=True, version=v2)
    assert res.candidates == ["IIIa"]
    # ICU monitoring alone: verified complication without a grading treatment -> I
    assert g([("icu_management", "not_applicable")], organ_count=0, version=v2).candidates == ["I"]
    # real grade IV keeps working (all IV labels in train have organ support)
    assert g([("icu_management", "not_applicable")], organ_count=1, version=v2).candidates == ["IVa"]
    assert g([("other_drug", "not_applicable")], organ_count=3, icu=True, version=v2).candidates == ["IVb"]
    assert g([("grade1_drug", "not_applicable")], death=True, version=v2).candidates == ["V"]


def test_default_config_uses_v2():
    cfg = load_config()
    assert cfg["rules"].endswith("cdc_v2.yaml")
    assert CdcRules.load(cfg.path(cfg["rules"])).version == "cdc_v2"
