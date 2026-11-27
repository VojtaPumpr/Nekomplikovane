"""Pipeline on SYN-0001 with hand-made (synthetic) LLM fixtures – project spec 6.6."""

import json
from pathlib import Path

import pytest

from cdc_harness.case import case_from_bundle, parse_xml
from cdc_harness.fhir_out import result_to_fhir
from cdc_harness.models import AnalysisResult
from cdc_harness.pipeline import analyze_case

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def result(syn1_case) -> AnalysisResult:
    from cdc_harness.config import load_config
    from cdc_harness.llm_client import FakeLLMClient

    cfg = load_config(overrides={"runs": {"n": 7, "workers": 1}, "llm": {"log_dir": None}, "day_summary": {"enabled": True}})
    return analyze_case(syn1_case, cfg, FakeLLMClient(Path(__file__).resolve().parents[1] / "fixtures" / "llm"))


def test_every_citation_points_to_original_text(result, syn1_case):
    """Critical property: content[start:end] == quote for every citation."""
    assert result.citations
    for c in result.citations:
        doc = syn1_case.document(c.document_reference_id)
        assert doc.content[c.start : c.end] == c.quote, c


def test_grade_and_runs(result):
    assert result.grade == "I"
    assert result.status == "preliminary"
    assert result.confidence.runs_total == 7 and result.confidence.runs_valid == 6
    assert result.confidence.agreement == pytest.approx(5 / 6, abs=1e-3)
    assert [r.valid for r in result.runs] == [True] * 6 + [False]


def test_complication_d5(result):
    assert len(result.complications) == 1
    c = result.complications[0]
    assert c.id == "C1" and c.onset_day == 5
    assert c.grade_candidates == ["I"]
    assert c.support == pytest.approx(5 / 6, abs=1e-3)  # run 5 missed it, run 7 invalid
    assert c.certainty == "certain" and c.status == "ai_certain"
    assert c.runs == [1, 2, 3, 4, 6]  # run 4 (onset D+6) matched via shared segment
    texts = [q.text for q in c.complication_quotes]
    assert "Od noci nauzea, 2x zvracela" in texts
    interventions = [q.text for q in c.intervention_quotes]
    assert "opětovně zavedena NGS" in interventions and "antiemetika (Degan, Torecan)" in interventions


def test_low_support_and_warnings(result):
    assert [c.onset_day for c in result.low_support] == [7]
    codes = {w.code: w for w in result.warnings}
    assert codes["INVALID_LLM_OUTPUT"].severity == "warning"
    assert "CITATION_NOT_FOUND" in codes  # hallucinated complication of run 6 dropped
    assert "INCOMPLETE_DOCUMENTATION" in codes
    assert "RUN_DISAGREEMENT" in codes
    assert "DISCHARGE_CONTRADICTION" in codes
    assert "MISSING_KEY_DOCUMENT" not in codes


def test_intraoperative(result):
    assert result.intraoperative.no_complications_stated.text == "peroperačně bez komplikací"
    assert [e.text for e in result.intraoperative.events] == ["Peroperačně podána 1 TU erymasy"]


def test_medication(result):
    med = result.medication
    by = {(m.name, m.phase): m for m in med.items}
    assert by[("Controloc", "preoperative")].source == "text"
    assert by[("cefazolin", "perioperative")].category == "antibiotic"
    assert by[("Degan", "postoperative")] and by[("Torecan", "postoperative")]
    assert by[("CLEXANE", "discharge")].category == "anticoagulant" and by[("CLEXANE", "discharge")].source == "eRecept"
    assert not any(m.name == "Metoclopramid" for m in med.items)  # unverified quote dropped
    assert [(a.substance, a.reaction) for a in med.allergies] == [("PNC", "exantém")]


def test_day_summaries_guard(result):
    days = {s.day: s.summary for s in result.day_summaries}
    assert 5 in days
    assert 7 not in days  # mentions infection on a day without complication -> dropped (P1 used)


def test_result_json_roundtrip(result):
    again = AnalysisResult.model_validate(json.loads(result.model_dump_json()))
    assert again == result


def test_fixture_matches_parser():
    """The committed bundle fixture is what the colleague's parser produces."""
    fixture = json.loads((Path(__file__).resolve().parents[1] / "fixtures" / "SYN-0001.bundle.json").read_text("utf-8"))
    fresh = parse_xml(REPO / "dataset" / "synthetic" / "SYN-0001_documents_content.xml")
    assert [e["resource"]["id"] for e in fixture["entry"]] == [e["resource"]["id"] for e in fresh["entry"]]
    assert case_from_bundle(fixture).documents[5].content == case_from_bundle(fresh).documents[5].content


def test_fhir_output(result):
    bundle = result_to_fhir(result, procedure_ref="Procedure/proc-surg-x")
    types = [e["resource"]["resourceType"] for e in bundle["entry"]]
    assert types.count("Observation") == 2  # patient grade + 1 complication
    assert "Condition" in types and "Device" in types and "Provenance" in types
    assert "MedicationStatement" in types and "AllergyIntolerance" in types
    obs = next(e["resource"] for e in bundle["entry"] if e["resource"]["resourceType"] == "Observation"
               and e["resource"]["id"].endswith("-grade"))
    assert obs["status"] == "preliminary"
    assert obs["valueCodeableConcept"]["coding"][0]["code"] == "I"


def test_fhir_output_has_no_empty_elements(result):
    """FHIR forbids empty arrays/objects (IRIS rejects them with EmptyObjectOrArray)."""

    def walk(v, path):
        if isinstance(v, dict):
            assert v, path
            for k, x in v.items():
                walk(x, f"{path}.{k}")
        elif isinstance(v, list):
            assert v, path
            for i, x in enumerate(v):
                walk(x, f"{path}[{i}]")
        else:
            assert v not in (None, ""), path

    for e in result_to_fhir(result)["entry"]:
        walk(e["resource"], e["resource"]["resourceType"])
