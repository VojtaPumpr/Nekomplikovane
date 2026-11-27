from cdc_harness.prep.segment import PHASE_OP, PHASE_POST, PHASE_PRE, prepare_case, render_document, split_lines
from cdc_harness.timeutil import day_label, parse_day_label, parse_rel


def test_parse_relative_times():
    assert parse_rel("D+5 05:43:00").day == 5
    assert parse_rel("D+5 05:43:00").hhmm == "05:43"
    assert parse_rel("D-3").day == -3 and parse_rel("D-3").minutes is None
    assert parse_rel("D+9T10:02:00").hhmm == "10:02"
    assert parse_rel("D+6-09:14").day == 6
    assert parse_rel("nonsense") is None
    assert day_label(0) == "D0" and day_label(5) == "D+5" and day_label(-2) == "D-2"
    assert parse_day_label("D+0") == 0 and parse_day_label("D-3") == -3


def test_split_lines_offsets_point_to_original():
    content = "  first\n\nthird line\r\nlast"
    lines = split_lines(content)
    assert [n for n, *_ in lines] == [1, 2, 3, 4]
    for _, start, end, text in lines:
        assert content[start:end] == text
    assert lines[2][3] == "third line"  # CR stripped from the segment, offsets still valid


def test_prepare_syn1(syn1_case):
    p = prepare_case(syn1_case)
    types = [d.doc.doc_type for d in p.documents]
    assert "OPE.Protokol" in types and "INP.ZaverecnaZprava" in types
    assert not p.missing_key_documents
    # documents outside the window (D-88, D-24, D-9) are not sent
    assert {d.rel_time.day for d in p.out_of_window} == {-88, -24, -9}
    # documents without text in the window are reported, not sent
    assert {d.doc_type for d in p.empty_in_window} == {"INP.HospZprava", "RCP.Hlavicka"}
    phases = {d.doc.doc_type + str(d.doc.day): d.phase for d in p.documents}
    assert phases["OPE.Protokol0"] == PHASE_OP
    assert phases["INP.Epikriza0"] == PHASE_POST  # day-based phase (DECISIONS.md)
    assert phases["PAC.Anamneza-3"] == PHASE_PRE
    # every segment maps back to the original text
    for seg in p.segments.values():
        doc = syn1_case.document(seg.doc_ref)
        assert doc.content[seg.start : seg.end] == seg.text


def test_render_skips_empty_lines_but_keeps_numbers(syn1_case):
    p = prepare_case(syn1_case)
    ope = next(d for d in p.documents if d.doc.doc_type == "OPE.Protokol")
    text = render_document(ope)
    assert text.startswith(f"=== [{ope.key} | D+0 11:20 | OPE.Protokol | operace] ===")
    assert f"[{ope.key}:L2]" not in text  # empty line not printed
    assert f"[{ope.key}:L43] ATB profylaxe: cefazolin" in text


def test_truncation_drops_preoperative_first(syn1_case):
    p = prepare_case(syn1_case, max_prompt_tokens=4000)
    assert p.truncated
    assert all(d.day < 0 for d in p.truncated)
    assert any("anesteziolog" in d.doc.content.lower() for d in p.documents)
    assert any(d.doc.doc_type == "INP.ZaverecnaZprava" for d in p.documents)
