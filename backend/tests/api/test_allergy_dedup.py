"""Allergy from the record and the same allergy found by the analysis are shown once."""

from app.api.routes import _allergy_key


def test_same_allergy_with_different_dash_or_case_has_same_key():
    assert _allergy_key("jód - kopřivka") == _allergy_key("Jód – kopřivka") == "jod koprivka"
    assert _allergy_key("PNC") in _allergy_key("PNC - exantém")
