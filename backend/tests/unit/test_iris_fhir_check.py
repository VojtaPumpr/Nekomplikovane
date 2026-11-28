"""IrisFhirRepository error handling – no IRIS needed (httpx mock transport)."""

import pytest


def _httpx():
    return pytest.importorskip("httpx")


def _repo(handler):
    httpx = _httpx()
    from storage.iris.fhir import IrisFhirRepository

    repo = IrisFhirRepository("http://iris.test/fhir/r4", "u", "p")
    repo._http = httpx.Client(transport=httpx.MockTransport(handler))
    return repo


def test_ok_and_404():
    httpx = _httpx()
    repo = _repo(lambda req: httpx.Response(404) if "missing" in req.url.path else httpx.Response(200, json={"id": "x"}))
    assert repo.get("Patient", "x") == {"id": "x"}
    assert repo.get("Patient", "missing") is None


def test_error_carries_operation_outcome_text():
    httpx = _httpx()
    repo = _repo(lambda req: httpx.Response(400, json={"resourceType": "OperationOutcome", "issue": [{"diagnostics": "bad ref"}]}))
    with pytest.raises(httpx.HTTPStatusError, match="bad ref"):
        repo.put_bundle({"resourceType": "Bundle", "type": "transaction", "entry": []})


def test_derived_from_only_allowed_targets():
    """Observation.derivedFrom must not reference AllergyIntolerance/DiagnosticReport (IRIS 400)."""
    from cdc_harness.fhir_out import derived_from

    refs = ["DocumentReference/d1", "AllergyIntolerance/a1", "DiagnosticReport/r1", "Observation/o1", None]
    assert derived_from(refs) == [{"reference": "DocumentReference/d1"}, {"reference": "Observation/o1"}]
