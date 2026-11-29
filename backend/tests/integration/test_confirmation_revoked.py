"""Changing citations after the physician confirmed a complication revokes the confirmation."""

import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts"))


def _container():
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
    return c


def test_citation_change_after_confirm_requires_new_confirmation():
    c = _container()
    user = c.app.get_user_by_login("lekar")
    eid = c.clinical.encounters("pat-07")[0]["id"]
    comp = c.results.complications(eid, "doctor")[0][0]
    assert comp.status != "confirmed" and len(comp.complication_quotes) + len(comp.intervention_quotes) >= 2

    c.review.act(comp.id, user, "confirm", grade=comp.grade_candidates[-1] if len(comp.grade_candidates) == 1 else "I")
    assert c.results.complications(eid, "doctor")[0][0].status == "confirmed"

    quote = (comp.intervention_quotes or comp.complication_quotes)[-1]
    c.review.act(comp.id, user, "remove_citation", citation_id=quote.citation_id)
    after = c.results.complications(eid, "doctor")[0][0]
    assert after.status not in ("confirmed", "regraded") and after.confirmation_revoked

    c.review.act(comp.id, user, "confirm", grade=after.grade_candidates[-1] if len(after.grade_candidates) == 1 else "I")
    again = c.results.complications(eid, "doctor")[0][0]
    assert again.status == "confirmed" and not again.confirmation_revoked

    c.review.act(comp.id, user, "restore_citation", citation_id=quote.citation_id)
    assert c.results.complications(eid, "doctor")[0][0].confirmation_revoked


def test_undo_of_the_citation_change_restores_the_confirmation():
    c = _container()
    user = c.app.get_user_by_login("lekar")
    eid = c.clinical.encounters("pat-07")[0]["id"]
    comp = c.results.complications(eid, "doctor")[0][0]
    c.review.act(comp.id, user, "confirm", grade=comp.grade_candidates[-1] if len(comp.grade_candidates) == 1 else "I")
    quote = (comp.intervention_quotes or comp.complication_quotes)[-1]
    c.review.act(comp.id, user, "remove_citation", citation_id=quote.citation_id)
    c.review.act(comp.id, user, "undo")
    back = c.results.complications(eid, "doctor")[0][0]
    assert back.status == "confirmed" and not back.confirmation_revoked
