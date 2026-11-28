"""Shared contract tests for storage implementations (memory always, IRIS with -m iris)."""

import uuid

import pytest

from storage.interfaces import FewShotRecord


def _memory():
    from storage.memory.app import InMemoryAppRepository
    from storage.memory.fhir import InMemoryFhirRepository
    from storage.memory.vector import InMemoryVectorIndex

    return InMemoryFhirRepository(), InMemoryAppRepository(), InMemoryVectorIndex()


def _iris():
    from storage.iris.app import IrisAppRepository
    from storage.iris.fhir import IrisFhirRepository
    from storage.iris.vector import IrisVectorIndex

    return IrisFhirRepository.from_env(), IrisAppRepository(), IrisVectorIndex.from_env(dim=3)


@pytest.fixture(params=[pytest.param("memory"), pytest.param("iris", marks=pytest.mark.iris)])
def repos(request):
    return _memory() if request.param == "memory" else _iris()


def test_fhir_versioning(repos):
    fhir, _, _ = repos
    fhir.put({"resourceType": "Patient", "id": "contract-1", "gender": "female"})
    fhir.put({"resourceType": "Patient", "id": "contract-1", "gender": "male"})
    assert fhir.get("Patient", "contract-1")["gender"] == "male"
    hist = fhir.history("Patient", "contract-1")
    assert [h["gender"] for h in hist][-2:] == ["female", "male"]
    assert fhir.get("Patient", "nope-xyz") is None


def test_fhir_search_by_encounter(repos):
    fhir, _, _ = repos
    fhir.put({"resourceType": "Encounter", "id": "contract-e", "status": "finished", "class": {"code": "IMP"},
              "subject": {"reference": "Patient/contract-1"}})
    fhir.put({"resourceType": "DocumentReference", "id": "contract-d", "status": "current", "content": [{"attachment": {"title": "x"}}],
              "subject": {"reference": "Patient/contract-1"}, "context": {"encounter": [{"reference": "Encounter/contract-e"}]}})
    assert [r["id"] for r in fhir.search("DocumentReference", encounter="Encounter/contract-e")] == ["contract-d"]
    assert [r["id"] for r in fhir.search("Encounter", patient="Patient/contract-1")] == ["contract-e"]


def test_app_repository(repos):
    _, app, _ = repos
    # IRIS persists between runs – use unique IDs so the contract test is isolated
    suffix = uuid.uuid4().hex[:8]
    login = f"contract-{suffix}"
    eid = f"contract-e-{suffix}"
    analysis = f"contract-a-{suffix}"
    u = app.add_user({"login": login, "display_name": "X", "role": "doctor", "password_hash": "h"})
    assert app.get_user_by_login(login)["id"] == u["id"]
    app.add_favorite(u["id"], "p1")
    app.add_favorite(u["id"], "p2")
    app.remove_favorite(u["id"], "p1")
    assert app.list_favorites(u["id"]) == ["p2"]
    app.save_result(eid, {"analysis_id": f"{analysis}-1"})
    app.save_result(eid, {"analysis_id": f"{analysis}-2"})
    assert app.latest_result(eid)["analysis_id"] == f"{analysis}-2" and len(app.list_results(eid)) == 2  # never overwritten
    assert app.encounter_of_analysis(f"{analysis}-1") == eid
    app.add_review_action({"complication_id": f"{analysis}-2.C1", "encounter_id": eid, "user_id": u["id"], "action": "confirm"})
    assert len(app.list_review_actions(complication_id=f"{analysis}-2.C1")) == 1


def test_vector_index(repos):
    _, _, vec = repos
    vec.clear()
    vec.upsert(FewShotRecord("A", "train", "I", "x", "r", [1.0, 0.0, 0.0]))
    vec.upsert(FewShotRecord("B", "train", "II", "y", "r", [0.0, 1.0, 0.0]))
    vec.upsert(FewShotRecord("C", "train", "II", "z", "r", [0.7, 0.7, 0.0]))
    assert [r.case_id for r in vec.query([1.0, 0.1, 0.0], k=2)] == ["A", "C"]
    assert [r.case_id for r in vec.query([1.0, 0.1, 0.0], k=1, grade="II")] == ["C"]
    assert [r.case_id for r in vec.query([1.0, 0.1, 0.0], k=1, exclude={"A"})] == ["C"]
    assert vec.count() == 3


def test_relative_data_dir_resolves_to_repo_root(monkeypatch, tmp_path):
    """Seed runs from the repo root, the backend from backend/: both must use the same store."""
    from storage.factory import REPO_DIR, data_dir

    monkeypatch.setenv("DATA_DIR", "./data")
    monkeypatch.chdir(tmp_path)
    assert data_dir() == (REPO_DIR / "data").resolve()
