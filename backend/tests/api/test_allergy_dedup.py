"""Allergy from the record and the same allergy found by the analysis are shown once."""

from app.api.routes import _allergy_key


def test_same_allergy_with_different_dash_or_case_has_same_key():
    assert _allergy_key("jód - kopřivka") == _allergy_key("Jód – kopřivka") == "jod koprivka"
    assert _allergy_key("PNC") in _allergy_key("PNC - exantém")


def test_ai_copy_of_an_allergy_is_not_a_record_allergy():
    """The analysis' FHIR mirror writes AllergyIntolerance too – it must not show up as the record."""
    from app.services.clinical import ClinicalService, is_ai_generated
    from storage.memory.fhir import InMemoryFhirRepository

    fhir = InMemoryFhirRepository()
    fhir.put({"resourceType": "AllergyIntolerance", "id": "allergy-1", "patient": {"reference": "Patient/p1"},
              "code": {"text": "PNC - exantém"}})
    fhir.put({"resourceType": "AllergyIntolerance", "id": "an-0123abcd4567-allergy-1", "patient": {"reference": "Patient/p1"},
              "code": {"text": "PNC"}})  # written before the tag existed
    fhir.put({"resourceType": "AllergyIntolerance", "id": "x-2", "patient": {"reference": "Patient/p1"},
              "meta": {"tag": [{"code": "ai-generated"}]}, "code": {"text": "jód"}})
    fhir.put({"resourceType": "AllergyIntolerance", "id": "allergy-2", "patient": {"reference": "Patient/p1"},
              "code": {"text": "PNC – exantém"}})  # same allergy, other dash
    assert ClinicalService(fhir).record_allergies("p1") == ["PNC - exantém"]
    assert is_ai_generated({"id": "an-0123abcd4567-allergy-1"}) and not is_ai_generated({"id": "allergy-1"})
