"""Facts extraction and the indicator table (management statistics)."""

import copy
import dataclasses

import pytest

from app.services.stats.facts import (
    CaseFacts,
    ComplicationLite,
    Exclusion,
    build_facts,
    classify_procedure,
    first_hospitalizations,
    history_blocks,
    load_config,
    mentions,
    tnm_stage,
)
from app.services.stats.table import COLUMNS, build_table


@pytest.fixture(scope="module")
def cfg():
    return load_config()


def _parts(bundle):
    rs = [e["resource"] for e in bundle["entry"]]
    pick = lambda t: [r for r in rs if r["resourceType"] == t]  # noqa: E731
    return pick("Patient")[0], pick("Encounter")[0], pick("Condition"), pick("Procedure")


def test_classify_procedure(cfg):
    assert classify_procedure("Pancreatoduodenectomia - pylorus preserving", cfg) == "HPD"
    assert classify_procedure("Pancreatoduodenectomia (Whipple)", cfg) == "HPD"
    assert classify_procedure("Pancreatectomia distalis cum splenectomia", cfg) == "LP"
    assert classify_procedure("Totální pankreatoduodenektomie", cfg) == "TPD"
    assert classify_procedure("Relaparotomia, haemostasis, packing", cfg) is None


def test_history_blocks_skip_family_history():
    text = "RA: otec diabetes mellitus, matka zemřela\nOA: Arteriální hypertenze\n    DM 2. typu\nFA: Eliquis 5 mg\nAbusus: 0"
    blocks = history_blocks(text)
    joined = "\n".join(blocks)
    assert "hypertenze" in joined and "DM 2" in joined and "Eliquis" in joined
    assert "otec" not in joined


def test_mentions_respects_negation(cfg):
    neg = cfg["text"]["negation"]
    pats = cfg["text"]["radiotherapy"]
    assert mentions(["adenoCa po neoadjuvantní radioterapii"], pats, neg)
    assert not mentions(["adenoCa, bez radioterapie"], pats, neg)


def test_tnm_stage():
    assert tnm_stage(["Histologie: pT2N1, stadium IIb."], True) == "2"
    assert tnm_stage(["bez zmínky"], True) == "unknown"
    assert tnm_stage(["stadium III"], False) == "missing"


def test_facts_syn1(syn1_bundle, syn1_case, cfg):
    patient, enc, conds, procs = _parts(syn1_bundle)
    f = build_facts(syn1_case, patient, enc, conds, procs, None, cfg)
    assert isinstance(f, CaseFacts)
    assert f.procedure_type == "HPD" and not f.laparoscopic
    assert f.dg_c25 and f.dg_c
    assert (f.male, f.age) == (False, 58)  # header of the discharge summary "[žena, 58 let]"
    assert f.los_days == 14  # D-3 .. D+11
    assert not f.death_90 and not f.surgical_complication
    assert f.department == "Chirurgická klinika"
    assert f.cdc_grade is None and not f.analysed


def test_facts_death_from_clavien_dindo_v(syn1_bundle, syn1_case, cfg):
    patient, enc, conds, procs = _parts(syn1_bundle)
    comps = [ComplicationLite("V", True, 25, "confirmed"), ComplicationLite(None, False, 3, "ai_suspected")]
    f = build_facts(syn1_case, patient, enc, conds, procs, comps, cfg)
    assert f.death_90 and f.death_day == 25
    assert not f.death_hospital  # discharged D+11
    assert f.cdc_grade == "V" and f.cdc_pending


def test_facts_patient_record_wins_and_department_assignment(syn1_bundle, syn1_case, cfg):
    patient, enc, conds, procs = _parts(syn1_bundle)
    patient = {**patient, "gender": "male", "birthDate": "1950-01-01", "deceasedDateTime": "2020-02-01"}
    c2 = copy.deepcopy(cfg)
    c2["departments"]["assignments"] = {"SYN-0001": "Chirurgie B"}
    f = build_facts(syn1_case, patient, enc, conds, procs, None, c2)
    assert (f.male, f.age, f.department) == (True, 70, "Chirurgie B")
    assert f.death_90 and f.sources["death"] == "Patient.deceasedDateTime"


def test_acute_pancreatitis_excluded(syn1_bundle, syn1_case, cfg):
    patient, enc, conds, procs = _parts(syn1_bundle)
    k85 = {"resourceType": "Condition", "id": "c-k85", "code": {"coding": [{"code": "K859"}]}}
    out = build_facts(syn1_case, patient, enc, conds + [k85], procs, None, cfg)
    assert isinstance(out, Exclusion) and out.reason == "acute_pancreatitis"


def test_further_operation_is_surgical_complication(syn1_bundle, syn1_case, cfg):
    patient, enc, conds, procs = _parts(syn1_bundle)
    relap = {"resourceType": "Procedure", "id": "proc-surg-relap", "code": {"text": "Relaparotomia, lavage, drainage"},
             "performedPeriod": {"start": "2020-01-12T09:00:00+01:00"}}
    f = build_facts(syn1_case, patient, enc, conds, procs + [relap], None, cfg)
    assert f.procedure_type == "HPD" and f.surgical_complication


def _fact(i, dep="A", death=False, age=60, male=True, **kw):
    base = dict(
        case_id=f"C{i}", encounter_id=f"e{i}", patient_id=f"p{i}", department=dep, operator=None, start=f"2020-01-{i % 28 + 1:02d}",
        year=2020, procedure_type="HPD", procedure_name="x", laparoscopic=False, age=age, male=male, los_days=10.0,
        death_90=death, death_hospital=death, death_day=5 if death else None, followup_days=30,
        surgical_complication=False, other_complication=False, dg_c25=True, dg_c=True, chemotherapy=False,
        radiotherapy=False, diabetes=False, anticoagulants=False, hypertension=False, tnm="unknown",
        cdc_grade="0", cdc_pending=False, analysed=True, sources={},
    )
    base.update(kw)
    return CaseFacts(**base)


def test_first_hospitalization_per_patient():
    a = _fact(1, start="2020-03-01")
    b = dataclasses.replace(_fact(2, start="2019-01-01"), patient_id="p1")
    keep, excl = first_hospitalizations([a, b])
    assert [f.case_id for f in keep] == ["C2"] and excl[0].reason == "readmission"


def test_table_rows_and_columns(cfg):
    facts = [_fact(i, "A", death=i < 2, age=50 + i) for i in range(20)] + [_fact(100 + i, "B", age=60 + i) for i in range(10)]
    t = build_table(facts, cfg)
    assert [c["label"] for c in t["columns"]][:3] == ["Počet případů", "Standardizovaná 90denní mortalita", "Interval spolehlivosti"]
    assert len(t["columns"]) == len(COLUMNS) == 27
    assert t["reference"]["cells"]["std_mortality_90"]["text"] == "6,64 %"
    assert t["reference"]["cells"]["ci_90"]["text"] == "-"
    assert [r["label"] for r in t["rows"]] == ["A", "B"]
    assert t["total"]["cells"]["cases"]["text"] == "30"
    assert t["rows"][0]["cells"]["crude_mortality_90"]["text"] == "10,00 % (2)"
    assert t["rows"][0]["cells"]["HPD"]["text"] == "100,00 %"
    assert t["rows"][0]["cells"]["tnm_unknown"]["text"] == "100,00 % (20)"
    assert t["rows"][0]["cells"]["std_mortality_90"]["signal"] in ("red", "orange", "green")
    assert t["cdc_distribution"][-1]["counts"]["0"] == 30
    assert any("kratší než 90 dní" in n for n in t["notes"])


def test_table_year_filter_and_operation_grouping(cfg):
    facts = [_fact(1, year=2020), _fact(2, year=2021, procedure_type="LP")]
    assert build_table(facts, cfg, year_from=2021)["total"]["n"] == 1
    t = build_table(facts, cfg, group_by="operation")
    assert [r["label"] for r in t["rows"]] == ["Levostranná pankreatektomie", "Pravostranná hemipankreatoduodenektomie"]
    assert t["period"]["available_years"] == [2020, 2021]


def test_table_without_deaths_falls_back_to_national_reference(cfg):
    t = build_table([_fact(i) for i in range(7)], cfg)
    cell = t["total"]["cells"]["std_mortality_90"]
    assert cell["text"] == "0,00 %" and cell["signal"] == "orange"  # 7 cases cannot prove anything
    assert t["total"]["cells"]["ci_90"]["text"] == "0,00 %; 18,44 %"
    assert "bez adjustace" in cell["note"]
    assert not t["model"]["fitted"]


def test_demographics_from_demo_header(syn1_bundle, syn1_case, cfg):
    """Demo dataset header 'Pacient:  NOVÁKOVÁ Jana, RČ 655312/1234, 58 let' (no FHIR demographics)."""
    patient, enc, conds, procs = _parts(syn1_bundle)
    case = copy.deepcopy(syn1_case)
    for d in case.documents:
        if d.has_text:
            d.content = d.content.replace("SYN-0001 ([žena, 58 let])", "NOVÁKOVÁ Jana, RČ 665312/1234, 58 let")
            d.content = d.content.replace("[žena, 58 let]", "665312/1234")
    assert not any("let]" in d.content for d in case.documents if d.has_text)
    f = build_facts(case, patient, enc, conds, procs, None, cfg)
    assert (f.male, f.age, f.sources["age"]) == (False, 58, "text")


def test_day_of_relative_and_calendar():
    from datetime import date

    from app.services.stats.facts import day_of
    op = date(2025, 3, 12)
    assert day_of("d+20", op) == 20 and day_of("d-2", None) == -2
    assert day_of("1. 4. 2025", op) == 20 and day_of("10.3.2025", op) == -2
    assert day_of("1. 4. 2025", None) is None


def test_department_drill_down_to_operators(cfg):
    facts = ([_fact(i, "A", operator="MUDr. X") for i in range(6)] + [_fact(10 + i, "A", operator="MUDr. Y") for i in range(3)]
             + [_fact(20, "A")] + [_fact(30 + i, "B", operator="MUDr. Z") for i in range(4)])
    t = build_table(facts, cfg)
    a = t["rows"][0]
    assert a["label"] == "A" and [c["label"] for c in a["children"]] == ["MUDr. X", "MUDr. Y", "Operatér neuveden"]
    assert [c["n"] for c in a["children"]] == [6, 3, 1] and a["children"][0]["kind"] == "subgroup"
    assert a["children"][0]["cells"]["cases"]["text"] == "6"
    assert t["total"]["children"] == [] and t["reference"]["children"] == []
    by_op = build_table(facts, cfg, group_by="operator")
    assert by_op["title"] == "Porovnání výstupů dle lékaře (operatéra)"
    assert [r["label"] for r in by_op["rows"]] == ["MUDr. X", "MUDr. Z", "MUDr. Y", "Operatér neuveden"]
    assert all(r["children"] == [] for r in by_op["rows"])


def test_operator_from_procedure_performer(syn1_bundle, syn1_case, cfg):
    patient, enc, conds, procs = _parts(syn1_bundle)
    procs = copy.deepcopy(procs)
    surg = next(p for p in procs if p["id"].startswith("proc-surg"))
    surg["performer"] = [{"function": {"text": "1. asistent"}, "actor": {"display": "MUDr. B"}},
                         {"function": {"text": "operatér"}, "actor": {"display": "MUDr. A"}}]
    assert build_facts(syn1_case, patient, enc, conds, procs, None, cfg).operator == "MUDr. A"
