import pytest

from cdc_harness.citations.verify import clean_quote, verify_quote
from cdc_harness.prep.segment import prepare_case


@pytest.fixture(scope="module")
def prepared(syn1_case):
    return prepare_case(syn1_case)


def _check(prepared, vq):
    doc = prepared.case.document(vq.doc_ref)
    assert doc.content[vq.start : vq.end] == vq.quote_verbatim


def test_exact(prepared):
    vq = verify_quote(prepared, "D13:L10", "opětovně zavedena NGS")
    assert vq.match == "exact" and vq.quote_verbatim == "opětovně zavedena NGS"
    _check(prepared, vq)


def test_normalized_whitespace_and_case(prepared):
    vq = verify_quote(prepared, "D13:L10", "od noci nauzea,   2X ZVRACELA")
    assert vq.match == "normalized"
    assert vq.quote_verbatim == "Od noci nauzea, 2x zvracela"
    _check(prepared, vq)


def test_fuzzy(prepared):
    vq = verify_quote(prepared, "D13:L10", "antiemetika (Degan a Torecan)")
    assert vq.match == "fuzzy"
    _check(prepared, vq)
    assert "Degan" in vq.quote_verbatim


def test_neighbor_line(prepared):
    # quote is on L10, model cited L9 -> found in the neighbouring line
    vq = verify_quote(prepared, "D13:L9", "opětovně zavedena NGS")
    assert vq is not None and vq.segment_id == "D13:L10"
    _check(prepared, vq)


def test_not_found(prepared):
    assert verify_quote(prepared, "D13:L10", "podán Metoclopramid 10 mg i.v.") is None
    assert verify_quote(prepared, "D99:L1", "cokoliv") is None
    assert verify_quote(prepared, "D13:L10", "") is None


def test_quote_cleanup():
    assert clean_quote("[D13:L10] „opětovně zavedena NGS…“") == "opětovně zavedena NGS"
    assert clean_quote('"...antiemetika"') == "antiemetika"


def test_prefix_in_quote_is_tolerated(prepared):
    vq = verify_quote(prepared, "D13:L10", "[D13:L10] opětovně zavedena NGS")
    assert vq.match == "exact"


def test_wrong_line_falls_back_to_whole_document(prepared):
    # real gpt-oss-120b output: quote is on L10, model cited L8 (outside ±1 neighbours)
    vq = verify_quote(prepared, "D13:L8", "opětovně zavedena NGS")
    assert vq is not None and vq.segment_id == "D13:L10" and vq.match == "exact"
    _check(prepared, vq)
    # non-existent line number in an existing document
    vq = verify_quote(prepared, "D13:L999", "opětovně zavedena NGS")
    assert vq is not None and vq.segment_id == "D13:L10"


def test_document_fallback_is_not_fuzzy(prepared):
    # paraphrase is accepted (fuzzy) only near the cited line, never in the whole-document fallback
    assert verify_quote(prepared, "D13:L1", "antiemetika (Degan a Torecan)") is None
