"""Later days of a complication (days of its citations) are marked on the timeline."""

import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts"))


def test_complication_course_days():
    import seed_demo
    from app.container import Container
    from app.settings import Settings
    from cdc_harness.config import load_config
    from storage.memory.app import InMemoryAppRepository
    from storage.memory.fhir import InMemoryFhirRepository
    from storage.memory.vector import InMemoryVectorIndex

    settings = Settings(llm_mode="fake", data_dir=Path(tempfile.mkdtemp()),
                        llm_fixtures=[REPO / "backend/tests/fixtures/llm", REPO / "backend/tests/fixtures/llm_demo"])
    c = Container(settings, InMemoryFhirRepository(), InMemoryAppRepository(), InMemoryVectorIndex(),
                  load_config(overrides={"llm": {"log_dir": None}, "runs": {"workers": 1}}))
    seed_demo.seed(c)
    checked = 0
    for p in c.clinical.patients():
        for e in c.clinical.encounters(p["id"]):
            active, _ = c.results.complications(e["id"], "doctor")
            later = {q.day for comp in active for q in [*comp.complication_quotes, *comp.intervention_quotes]
                     if q.day is not None and q.day > comp.day} - {comp.day for comp in active}
            if not later:
                continue
            days = {d.day: d for d in c.results.timeline(e["id"], "doctor").days}
            for d in later:
                assert days[d].complication_course and days[d].complication_tone is not None
                assert days[d].complication_quote
            for comp in active:
                assert not days[comp.day].complication_course
            checked += 1
    assert checked, "demo seed should contain a complication cited on a later day"


def test_complication_day_is_the_day_of_its_citations():
    """The model's onset_day may differ from where the quotes are; the table shows the quotes' day."""
    import copy

    import seed_demo
    from app.container import Container
    from app.settings import Settings
    from cdc_harness.config import load_config
    from storage.memory.app import InMemoryAppRepository
    from storage.memory.fhir import InMemoryFhirRepository
    from storage.memory.vector import InMemoryVectorIndex

    settings = Settings(llm_mode="fake", data_dir=Path(tempfile.mkdtemp()),
                        llm_fixtures=[REPO / "backend/tests/fixtures/llm", REPO / "backend/tests/fixtures/llm_demo"])
    c = Container(settings, InMemoryFhirRepository(), InMemoryAppRepository(), InMemoryVectorIndex(),
                  load_config(overrides={"llm": {"log_dir": None}, "runs": {"workers": 1}}))
    seed_demo.seed(c)
    eid = c.clinical.encounters("pat-01")[0]["id"]
    active, _ = c.results.complications(eid, "doctor")
    quote_day = min(q.day for q in active[0].complication_quotes)
    raw = copy.deepcopy(c.app.latest_result(eid))
    raw["complications"][0]["onset_day"] = quote_day - 2  # model says two days earlier
    c.app.save_result(eid, raw)
    active, _ = c.results.complications(eid, "doctor")
    assert active[0].day == quote_day
    days = {d.day: d for d in c.results.timeline(eid, "doctor").days}
    assert days[quote_day].complication_tone is not None and not days[quote_day].complication_course
