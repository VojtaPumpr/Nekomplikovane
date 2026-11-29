"""Mapping of the analysis result to FHIR R4 (tech. spec 10.2, project spec 6.7).

Every resource id is derived from ``analysis_id``, so a new analysis never overwrites
an older one. Review actions create new versions of the grade Observation plus a
Provenance (see :func:`review_provenance`).
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone

from xml_parser.mapping import ATC_CZ_SYS

from .models import AnalysisResult, Citation

BASE = "https://mezi-radky.duckdns.org/fhir"
SD = BASE + "/StructureDefinition/"
CS_GRADE = BASE + "/CodeSystem/clavien-dindo"
CS_TEAM = BASE + "/CodeSystem/cdc-analysis"
AI_TAG = "ai-generated"


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


#: Observation.derivedFrom allows only these targets (FHIR R4; IRIS rejects others with
#: InvalidReferenceTarget). Citations of other records (AllergyIntolerance, DiagnosticReport,
#: MedicationRequest …) stay in the citation extension, which references any resource.
DERIVED_FROM_TYPES = {"DocumentReference", "ImagingStudy", "Media", "QuestionnaireResponse", "Observation", "MolecularSequence"}


def derived_from(refs) -> list[dict]:
    return [{"reference": r} for r in refs if r and r.split("/", 1)[0] in DERIVED_FROM_TYPES]


def citation_extension(c: Citation) -> dict:
    return {
        "url": SD + "citation",
        "extension": [
            {"url": "document", "valueReference": {"reference": c.document_reference_id}},
            {"url": "segment", "valueString": c.segment_id},
            {"url": "start", "valueInteger": c.start},
            {"url": "end", "valueInteger": c.end},
            {"url": "quote", "valueString": c.quote},
            {"url": "match", "valueCode": c.match},
        ],
    }


def _grade_cc(grade: str) -> dict:
    code = "not-assigned" if grade == "not_assigned" else grade
    return {"coding": [{"system": CS_GRADE, "code": code}], "text": code}


def prune(value):
    """Remove empty lists/dicts/strings and None recursively (FHIR forbids empty elements)."""
    if isinstance(value, dict):
        out = {k: prune(v) for k, v in value.items()}
        return {k: v for k, v in out.items() if v not in (None, "", [], {})}
    if isinstance(value, list):
        out = [prune(v) for v in value]
        return [v for v in out if v not in (None, "", [], {})]
    return value


def _entry(resource: dict) -> dict:
    resource = prune(resource)
    return {
        "fullUrl": f"{BASE}/{resource['resourceType']}/{resource['id']}",
        "resource": resource,
        "request": {"method": "PUT", "url": f"{resource['resourceType']}/{resource['id']}"},
    }


def device_resource(result: AnalysisResult) -> dict:
    v = result.version
    did = "ai-cdc-" + "-".join(x for x in (v.prompt, v.rules)).replace("_", "-").lower()
    versions = [
        {"type": {"text": k}, "value": str(val)}
        for k, val in (("harness", v.harness), ("model", v.model), ("prompt", v.prompt), ("rules", v.rules),
                       ("embedding", v.embedding or "none"), ("few_shot", v.few_shot), ("n_runs", v.n_runs))
    ]
    return {
        "resourceType": "Device",
        "id": did,
        "deviceName": [{"name": "Komplikace mezi řádky – AI klasifikace Clavien–Dindo", "type": "user-friendly-name"}],
        "type": {"text": "AI model"},
        "version": versions,
    }


def result_to_fhir(result: AnalysisResult, procedure_ref: str | None = None) -> dict:
    """Transaction Bundle with the results of one analysis."""
    aid = result.analysis_id
    device = device_resource(result)
    cit_by_id = {c.id: c for c in result.citations}
    resources: list[dict] = [device]
    members = []
    for comp in result.complications:
        cond_id = f"{aid}-{comp.id.lower()}-cond"
        obs_id = f"{aid}-{comp.id.lower()}-grade"
        cits = [cit_by_id[i] for i in comp.citation_ids if i in cit_by_id]
        resources.append(
            {
                "resourceType": "Condition",
                "id": cond_id,
                "category": [{"coding": [{"system": CS_TEAM, "code": "postoperative-complication"}]}],
                "verificationStatus": {
                    "coding": [{
                        "system": "http://terminology.hl7.org/CodeSystem/condition-ver-status",
                        "code": "confirmed" if comp.status in ("confirmed", "regraded") else "provisional",
                    }]
                },
                "code": {"text": comp.description},
                "subject": {"reference": result.patient_id},
                "encounter": {"reference": result.encounter_id},
                "onsetString": f"D{comp.onset_day:+d}".replace("D+0", "D0"),
                "evidence": [{"detail": [{"reference": c.document_reference_id} for c in cits]}] if cits else [],
                "extension": [citation_extension(c) for c in cits]
                + [{"url": SD + "certainty", "valueCode": comp.certainty},
                   {"url": SD + "support", "valueDecimal": comp.support}],
            }
        )
        resources.append(
            {
                "resourceType": "Observation",
                "id": obs_id,
                "status": "preliminary",
                "code": {"coding": [{"system": CS_TEAM, "code": "complication-grade"}], "text": "Clavien-Dindo grade of complication"},
                "subject": {"reference": result.patient_id},
                "encounter": {"reference": result.encounter_id},
                "focus": [{"reference": f"Condition/{cond_id}"}],
                "valueCodeableConcept": _grade_cc(comp.grade_candidates[-1] if len(comp.grade_candidates) == 1 else "not_assigned"),
                "derivedFrom": derived_from(dict.fromkeys(c.document_reference_id for c in cits)),
                "device": {"reference": f"Device/{device['id']}"},
                "extension": [citation_extension(c) for c in cits]
                + [{"url": SD + "grade-candidates", "valueString": g} for g in comp.grade_candidates],
            }
        )
        members.append({"reference": f"Observation/{obs_id}"})

    derived = sorted({c.document_reference_id for c in result.citations})
    grade_obs = {
        "resourceType": "Observation",
        "id": f"{aid}-grade",
        "status": result.status,
        "code": {"coding": [{"system": CS_TEAM, "code": "clavien-dindo-grade"}], "text": "Clavien-Dindo grade"},
        "subject": {"reference": result.patient_id},
        "encounter": {"reference": result.encounter_id},
        "effectiveDateTime": result.created_at,
        "valueCodeableConcept": _grade_cc(result.grade),
        "component": [
            {"code": {"text": "confidence-score"}, "valueQuantity": {"value": result.confidence.score}},
            {"code": {"text": "confidence-level"}, "valueCodeableConcept": {"text": result.confidence.level}},
        ],
        "hasMember": members,
        "derivedFrom": derived_from(derived),
        "device": {"reference": f"Device/{device['id']}"},
        "extension": [{"url": SD + "grade-candidates", "valueString": g} for g in result.candidates]
        + [
            {"url": SD + "analysis-warning", "extension": [
                {"url": "code", "valueCode": w.code}, {"url": "severity", "valueCode": w.severity},
                {"url": "message", "valueString": w.message}]}
            for w in result.warnings
        ]
        + [{"url": SD + "analysis-id", "valueString": aid}],
    }
    if procedure_ref:
        grade_obs["focus"] = [{"reference": procedure_ref}]
    resources.append(grade_obs)
    resources.append(
        {
            "resourceType": "Provenance",
            "id": f"{aid}-prov-ai",
            "target": [{"reference": f"Observation/{aid}-grade"}] + members,
            "recorded": result.created_at,
            "activity": {"text": "ai-analysis"},
            "agent": [{"type": {"text": "author"}, "who": {"reference": f"Device/{device['id']}"}}],
        }
    )
    if result.medication:
        for m in result.medication.items:
            ext = [{"url": SD + "medication-phase", "valueCode": m.phase},
                   {"url": SD + "medication-category", "valueCode": m.category},
                   {"url": SD + "medication-source", "valueCode": m.source}]
            if m.citation_id and m.citation_id in cit_by_id:
                ext.append(citation_extension(cit_by_id[m.citation_id]))
            coding = [{"system": ATC_CZ_SYS, "code": m.atc}] if m.atc else []
            if m.atc_is_guess:
                ext.append({"url": SD + "atc-guess", "valueBoolean": True})
            resources.append({
                "resourceType": "MedicationStatement",
                "id": f"{aid}-{m.id}",
                "status": "active" if m.phase == "discharge" else "completed",
                "medicationCodeableConcept": {"coding": coding, "text": m.name},
                "subject": {"reference": result.patient_id},
                "context": {"reference": result.encounter_id},
                "dosage": [{"text": m.dose}] if m.dose else [],
                "extension": ext,
            })
        for i, a in enumerate(result.medication.allergies, 1):
            resources.append({
                "resourceType": "AllergyIntolerance",
                "id": f"{aid}-allergy-{i}",
                # found by the AI in the text – not the patient's allergy record (the app must not
                # list it as such; ClinicalService.record_allergies skips it)
                "meta": {"tag": [{"system": CS_TEAM, "code": AI_TAG}]},
                "verificationStatus": {"coding": [{
                    "system": "http://terminology.hl7.org/CodeSystem/allergyintolerance-verification",
                    "code": "unconfirmed",
                }]},
                "patient": {"reference": result.patient_id},
                "code": {"text": a.substance},
                "reaction": [{"manifestation": [{"text": a.reaction or "neuvedeno"}]}],
                "extension": [citation_extension(cit_by_id[a.citation_id])] if a.citation_id in cit_by_id else [],
            })
        for i, e in enumerate(result.medication.adverse_effects, 1):
            resources.append({
                "resourceType": "AdverseEvent",
                "id": f"{aid}-ae-{i}",
                "actuality": "actual",
                "subject": {"reference": result.patient_id},
                "encounter": {"reference": result.encounter_id},
                "event": {"text": e.effect},
                "suspectEntity": [{"instance": {"display": e.drug}}],
                "extension": [citation_extension(cit_by_id[e.citation_id])] if e.citation_id in cit_by_id else [],
            })
    return {"resourceType": "Bundle", "type": "transaction", "entry": [_entry(r) for r in resources]}


def annotate_procedure(procedure: dict, result: AnalysisResult) -> dict:
    """New version of the operation Procedure with perioperative events (``Procedure.complication``)."""
    proc = copy.deepcopy(procedure)
    cit_by_id = {c.id: c for c in result.citations}
    intra = result.intraoperative
    proc["complication"] = [{"text": e.description, "extension": [citation_extension(cit_by_id[e.citation_id])]}
                            for e in intra.events if e.citation_id in cit_by_id]
    if intra.no_complications_stated and intra.no_complications_stated.citation_id in cit_by_id:
        proc.setdefault("extension", []).append(
            {"url": SD + "no-intraoperative-complications",
             "extension": [citation_extension(cit_by_id[intra.no_complications_stated.citation_id])]}
        )
    return prune(proc)


def review_provenance(observation_ref: str, practitioner: str, activity: str, reason_code: str | None,
                      reason_text: str | None, pid: str) -> dict:
    """Provenance of a physician's review action (confirm / reject / regrade / undo)."""
    return prune({
        "resourceType": "Provenance",
        "id": pid,
        "target": [{"reference": observation_ref}],
        "recorded": _now(),
        "activity": {"text": activity},
        "reason": [{"coding": [{"system": CS_TEAM, "code": reason_code}], "text": reason_text or ""}] if reason_code else [],
        "agent": [{"type": {"text": "author"}, "who": {"display": practitioner}}],
    })
