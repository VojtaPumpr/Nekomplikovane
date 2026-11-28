"""Export analyses from one store and import them into another (scripts/export|import_analyses.py)."""

from __future__ import annotations

import copy
import json
import sys
import tempfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts"))


def _container(fhir=None):
    from app.container import Container
    from app.settings import Settings
    from cdc_harness.config import load_config
    from storage.memory.app import InMemoryAppRepository
    from storage.memory.fhir import InMemoryFhirRepository
    from storage.memory.vector import InMemoryVectorIndex

    settings = Settings(llm_mode="fake", data_dir=Path(tempfile.mkdtemp()),
                        llm_fixtures=[REPO / "backend/tests/fixtures/llm", REPO / "backend/tests/fixtures/llm_demo"])
    cfg = load_config(overrides={"llm": {"log_dir": None}, "runs": {"workers": 1}})
    return Container(settings, fhir or InMemoryFhirRepository(), InMemoryAppRepository(), InMemoryVectorIndex(), cfg)


@pytest.fixture(scope="module")
def source():
    import seed_demo

    c = _container()
    seed_demo.seed(c)
    return c


def _target(source, mutate=None):
    """Fresh app store over a copy of the source's FHIR data (as on a freshly loaded server)."""
    from storage.memory.fhir import InMemoryFhirRepository

    fhir = InMemoryFhirRepository()
    fhir._versions = copy.deepcopy(source.fhir._versions)
    if mutate:
        mutate(fhir)
    return _container(fhir)


def test_export_then_import_roundtrip(source):
    import export_analyses
    import import_analyses

    data = json.loads(json.dumps(export_analyses.export(source)))  # through JSON like the real file
    assert data["_format"] == import_analyses.FORMAT and data["count"] >= 1
    item = data["items"][0]
    assert item["case_id"] and item["documents"]
    assert "LLM_API_KEY" not in json.dumps(data)

    target = _target(source)
    eid = item["encounter_id"]
    assert target.results.analysis_info(eid).state == "none"

    report = import_analyses.import_items(target, data)
    assert report["failed"] == [] and len(report["imported"]) == data["count"]
    info = target.results.analysis_info(eid)
    assert info.state == "done" and info.analysis_id == item["result"]["analysis_id"]
    assert target.results.result(eid).grade == item["result"]["grade"]

    again = import_analyses.import_items(target, data)  # re-running is a no-op
    assert again["imported"] == [] and len(again["skipped"]) == data["count"]


def test_import_refuses_changed_document_text(source):
    import export_analyses
    import import_analyses

    data = export_analyses.export(source)
    item = data["items"][0]
    ref = next(iter(item["documents"]))
    rtype, rid = ref.split("/", 1)

    def mutate(fhir):
        doc = fhir._versions[(rtype, rid)][-1]
        att = doc["content"][0]["attachment"]
        if "data" in att:
            import base64

            text = base64.b64decode(att["data"]).decode("utf-8") + " změna"
            att["data"] = base64.b64encode(text.encode("utf-8")).decode("ascii")
        else:
            att["text"] = (att.get("text") or "") + " změna"

    target = _target(source, mutate)
    report = import_analyses.import_items(target, {**data, "items": [item]})
    assert report["imported"] == [] and "nesedí" in report["failed"][0]


def test_import_matches_by_case_id_when_ids_differ(source):
    import export_analyses
    import import_analyses

    data = export_analyses.export(source)
    item = copy.deepcopy(data["items"][0])
    real_eid = item["encounter_id"]
    item["encounter_id"] = "enc-does-not-exist"
    target = _target(source)
    report = import_analyses.import_items(target, {**data, "items": [item]})
    assert report["imported"] == [item["case_id"]]
    assert target.results.analysis_info(real_eid).state == "done"


def test_import_rejects_unknown_format(source):
    import import_analyses

    with pytest.raises(ValueError):
        import_analyses.import_items(_target(source), {"_format": "x", "items": []})
