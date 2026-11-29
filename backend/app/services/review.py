"""Physician review actions. Nothing is deleted: every action is a new record, a new
version of the complication's Observation and a Provenance (tech. spec 10.3, 11)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from cdc_harness.fhir_out import _grade_cc, review_provenance

from .results import CITATION_ACTIONS, ResultsService, _parse_ts, split_key


class ReviewError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


class ReviewService:
    def __init__(self, app_repo, fhir, results: ResultsService):
        self.app = app_repo
        self.fhir = fhir
        self.results = results

    def _locate(self, key: str):
        analysis_id, cid = split_key(key)
        eid = self.app.encounter_of_analysis(analysis_id)
        res = self.results.result(eid) if eid else None
        comp = next((c for c in res.complications if c.id == cid), None) if res and res.analysis_id == analysis_id else None
        if comp is None:
            raise ReviewError(404, "Komplikace nenalezena (nebo patří ke starší verzi analýzy).")
        return eid, res, comp

    def encounter_of(self, key: str) -> str:
        return self._locate(key)[0]

    def act(self, key: str, user: dict, action: str, grade: str | None = None,
            reason_code: str | None = None, reason_text: str | None = None, citation_id: str | None = None):
        eid, res, comp = self._locate(key)
        extra: dict = {}
        if action in CITATION_ACTIONS:
            extra = self._citation_record(res, comp, citation_id)
        if action == "confirm":
            if grade is None:
                if len(comp.grade_candidates) > 1:
                    raise ReviewError(422, "AI navrhla více stupňů – vyberte stupeň pro potvrzení.")
                grade = comp.grade_candidates[0]
        if action in ("reject", "regrade") and not reason_code:
            raise ReviewError(422, "Důvod je povinný.")
        if action == "undo":
            _, stack = self.results._effective_actions(key)
            if not stack:
                raise ReviewError(409, "Není co vrátit.")
            if datetime.now(timezone.utc) - _parse_ts(stack[-1]["created_at"]) > self.results.undo_window:
                raise ReviewError(409, "Akci lze vrátit jen do 10 minut.")
        self.app.add_review_action(
            {
                "complication_id": key, "encounter_id": eid, "analysis_id": res.analysis_id, "user_id": user["id"],
                "action": action, "grade": grade, "reason_code": reason_code, "reason_text": reason_text,
                **extra,
            }
        )
        view = self.results.complication_view(res, comp, self.results.clinical.case(eid))
        if action in CITATION_ACTIONS:
            self._write_citation_provenance(res, comp, user, action, extra, reason_text)
            if view.confirmation_revoked:
                # the FHIR Observation goes back to "preliminary" like after an undo
                self._write_fhir(res, comp, view, user, "revoke_confirmation", None, "citace změněny po potvrzení")
        else:
            self._write_fhir(res, comp, view, user, action, reason_code, reason_text)
        return eid, view

    def _citation_record(self, res, comp, citation_id: str | None) -> dict:
        """Where the citation lies in the original text – removals are keyed by this position."""
        own = {q.citation_id for q in comp.complication_quotes + comp.intervention_quotes}
        if not citation_id or citation_id not in own:
            raise ReviewError(404, "Citace k této komplikaci nepatří.")
        cit = next(c for c in res.citations if c.id == citation_id)
        return {
            "citation_id": citation_id,
            "document_id": cit.document_reference_id.split("/", 1)[1],
            "start": cit.start,
            "end": cit.end,
            "quote_text": cit.quote,
            "quote_kind": "complication" if citation_id in {q.citation_id for q in comp.complication_quotes} else "intervention",
        }

    def _write_citation_provenance(self, res, comp, user, action, rec, reason_text) -> None:
        obs_id = f"{res.analysis_id}-{comp.id.lower()}-grade"
        if self.fhir.get("Observation", obs_id) is None:
            return
        note = f"citace „{rec['quote_text']}“ (DocumentReference/{rec['document_id']} {rec['start']}–{rec['end']})"
        self.fhir.put(review_provenance(
            f"Observation/{obs_id}", user["display_name"], action, "irrelevant_citation" if action == "remove_citation" else None,
            note + (f" – {reason_text}" if reason_text else ""), f"{res.analysis_id}-prov-{uuid.uuid4().hex[:8]}",
        ))

    def _write_fhir(self, res, comp, view, user, action, reason_code, reason_text) -> None:
        obs_id = f"{res.analysis_id}-{comp.id.lower()}-grade"
        obs = self.fhir.get("Observation", obs_id)
        if obs is None:
            return  # result not mirrored to FHIR (e.g. stored before FHIR was available)
        if view.status == "rejected":
            obs["status"] = "cancelled"
        elif view.status in ("confirmed", "regraded"):
            obs["status"] = "final" if obs.get("status") == "preliminary" else "amended"
            obs["valueCodeableConcept"] = _grade_cc(view.grade or "not_assigned")
        else:  # undo back to the AI proposal
            obs["status"] = "preliminary"
            obs["valueCodeableConcept"] = _grade_cc(comp.grade_candidates[-1] if len(comp.grade_candidates) == 1 else "not_assigned")
        saved = self.fhir.put(obs)
        version = (saved.get("meta") or {}).get("versionId")
        ref = f"Observation/{obs_id}" + (f"/_history/{version}" if version else "")
        self.fhir.put(review_provenance(ref, user["display_name"], action, reason_code, reason_text,
                                        f"{res.analysis_id}-prov-{uuid.uuid4().hex[:8]}"))
