"""IrisFhirRepository error handling – no IRIS needed (httpx mock transport)."""

import pytest

httpx = pytest.importorskip("httpx")

from storage.iris.fhir import IrisFhirRepository


def _repo(handler):
    repo = IrisFhirRepository("http://iris.test/fhir/r4", "u", "p")
    repo._http = httpx.Client(transport=httpx.MockTransport(handler))
    return repo


def test_ok_and_404():
    repo = _repo(lambda req: httpx.Response(404) if "missing" in req.url.path else httpx.Response(200, json={"id": "x"}))
    assert repo.get("Patient", "x") == {"id": "x"}
    assert repo.get("Patient", "missing") is None


def test_error_carries_operation_outcome_text():
    repo = _repo(lambda req: httpx.Response(400, json={"resourceType": "OperationOutcome", "issue": [{"diagnostics": "bad ref"}]}))
    with pytest.raises(httpx.HTTPStatusError, match="bad ref"):
        repo.put_bundle({"resourceType": "Bundle", "type": "transaction", "entry": []})
