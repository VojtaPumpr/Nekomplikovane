"""Complications are looked for and cited only in daily epikrízy (team decision 2026-11-29)."""

from cdc_harness.config import load_config
from cdc_harness.extract.extractor import build_extract_messages, verify_extraction
from cdc_harness.models import ExtractionOutput
from cdc_harness.prep.segment import prepare_case, source_keys
from cdc_harness.rules.engine import CdcRules


def _first_segment(prepared, doc_type):
    for d in prepared.documents:
        if d.doc.doc_type == doc_type:
            for s in d.segments:
                if len(s.text.strip()) > 15:
                    return s
    raise AssertionError(f"no {doc_type} segment")


def test_prompt_shows_only_epikriza_and_operation_protocol(syn1_case):
    cfg = load_config()
    prepared = prepare_case(syn1_case)
    keys = source_keys(prepared, set(cfg["documents"]["extraction_types"]), set(cfg["documents"]["postoperative_source_types"]))
    user = build_extract_messages(prepared, "system", keys=keys)[1]["content"]
    assert "| INP.Epikriza |" in user and "| OPE.Protokol |" in user
    assert "| INP.ZaverecnaZprava |" not in user and "| RIS.Nalez |" not in user


def test_citations_outside_epikriza_are_dropped(syn1_case):
    cfg = load_config()
    prepared = prepare_case(syn1_case)
    rules = CdcRules.load(cfg.path(cfg["rules"]))
    allowed = source_keys(prepared, set(cfg["documents"]["complication_evidence_types"]), set(cfg["documents"]["postoperative_source_types"]))
    epi, final = _first_segment(prepared, "INP.Epikriza"), _first_segment(prepared, "INP.ZaverecnaZprava")

    def run(seg):
        out = ExtractionOutput.model_validate(
            {"complications": [{"description": "x", "onset_day": 1, "evidence": [{"segment_id": seg.segment_id, "quote": seg.text.strip()}]}]}
        )
        return verify_extraction(1, out, prepared, rules, cfg.get("citations", {}), allowed)

    assert len(run(epi).complications) == 1
    res = run(final)
    assert res.complications == [] and res.dropped and res.citation_matches.get("wrong_source") == 1


def test_postoperative_admission_report_is_a_source_preoperative_is_not(syn1_case):
    from cdc_harness.prep.segment import PHASE_POST

    prepared = prepare_case(syn1_case)
    keys = source_keys(prepared, {"INP.Epikriza"}, {"INP.PrijmaciZprava"})
    for d in prepared.documents:
        if d.doc.doc_type == "INP.PrijmaciZprava":
            assert (d.key in keys) == (d.phase == PHASE_POST)
        elif d.doc.doc_type != "INP.Epikriza":
            assert d.key not in keys
