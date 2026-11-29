"""REST API ``/api/v1`` (project spec 8.2)."""

from __future__ import annotations

import re
from datetime import date as date_type

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status

from cdc_harness.timeutil import parse_day_label

from ..auth.deps import container, current_user, ensure_patient_access, require_roles
from ..auth.security import create_token, verify_password
from ..services.clinical import (
    age_on,
    fold,
    patient_death_date,
    patient_name,
    patient_phone,
    patient_rc,
)
from ..services.review import ReviewError
from . import schemas as s

router = APIRouter(prefix="/api/v1")
DOCTOR = ("doctor",)
READERS = ("doctor", "staff", "admin")
MANAGEMENT = ("management", "admin")  # aggregated statistics only, no patient detail


def _me(u: dict) -> s.Me:
    return s.Me(id=u["id"], login=u["login"], display_name=u["display_name"], role=u["role"], patient_id=u.get("patient_id"))


@router.post("/auth/login", response_model=s.TokenResponse, tags=["auth"])
def login(body: s.LoginRequest, c=Depends(container)):
    user = c.app.get_user_by_login(body.login)
    if user is None or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Nesprávné jméno nebo heslo.")
    token = create_token(user["id"], user["role"], c.settings.jwt_secret, c.settings.jwt_ttl_minutes)
    return s.TokenResponse(access_token=token, user=_me(user))


@router.get("/me", response_model=s.Me, tags=["auth"])
def me(user=Depends(current_user)):
    return _me(user)


# ---------------------------------------------------------------- patients


def _summary(c, p: dict, favs: set[str], with_room: bool = False) -> s.PatientSummary:
    visit = c.clinical.visit_info(p["id"]) if with_room else {}
    return s.PatientSummary(
        id=p["id"], name=patient_name(p), birth_date=p.get("birthDate"), rc=patient_rc(p),
        case_ids=c.clinical.case_ids(p["id"]), is_favorite=p["id"] in favs,
        room=visit.get("room"),
        ward=visit.get("ward"),
        room_number=visit.get("room_number"),
    )


@router.get("/patients", response_model=list[s.PatientSummary], tags=["patients"])
def search_patients(
    q: str = Query("", description="jméno, RČ nebo ID"),
    with_room: bool = Query(False, description="parse room from the newest Epikríza (mobile)"),
    user=Depends(require_roles(*READERS)),
    c=Depends(container),
):
    favs = set(c.app.list_favorites(user["id"])) if user["role"] == "doctor" else set()
    found = c.clinical.search(q) if q.strip() else c.clinical.patients()
    return [_summary(c, p, favs, with_room) for p in found[:50]]


@router.get("/me/favorites", response_model=list[s.PatientSummary], tags=["patients"])
def favorites(
    with_room: bool = Query(False, description="parse room from the newest Epikríza (mobile)"),
    user=Depends(require_roles(*DOCTOR)),
    c=Depends(container),
):
    ids = c.app.list_favorites(user["id"])
    out = []
    for pid in ids:
        p = c.clinical.patient(pid)
        if p:
            out.append(_summary(c, p, set(ids), with_room))
    return out


@router.put("/me/favorites/{patient_id}", status_code=204, tags=["patients"])
def add_favorite(patient_id: str, user=Depends(require_roles(*DOCTOR)), c=Depends(container)):
    if c.clinical.patient(patient_id) is None:
        raise HTTPException(404, "Pacient nenalezen.")
    c.app.add_favorite(user["id"], patient_id)


@router.delete("/me/favorites/{patient_id}", status_code=204, tags=["patients"])
def remove_favorite(patient_id: str, user=Depends(require_roles(*DOCTOR)), c=Depends(container)):
    c.app.remove_favorite(user["id"], patient_id)


def _allergy_key(text: str) -> str:
    """Allergy text for comparison: folded, dashes/punctuation/spaces unified ("jód - kopřivka" == "Jód – kopřivka")."""
    return " ".join(re.sub(r"[^\w]+", " ", fold(text)).split())


@router.get("/patients/{patient_id}", response_model=s.PatientDetail, tags=["patients"])
def patient_detail(patient_id: str, user=Depends(current_user), c=Depends(container)):
    ensure_patient_access(user, patient_id)
    p = c.clinical.patient(patient_id)
    if p is None:
        raise HTTPException(404, "Pacient nenalezen.")
    encs = c.clinical.encounters(patient_id)
    current = encs[0]["id"] if encs else None
    case = c.clinical.case(current) if current else None
    allergies = [s.Allergy(text=a, source="record") for a in c.clinical.record_allergies(patient_id)]
    for e in encs:
        res = c.results.result(e["id"])
        if res and res.medication:
            for a in res.medication.allergies:
                text = f"{a.substance} – {a.reaction}" if a.reaction else a.substance
                key, substance = _allergy_key(text), _allergy_key(a.substance)
                # the record says "jód - kopřivka", the analysis "jód – kopřivka": same allergy
                if not any(key in _allergy_key(x.text) or _allergy_key(x.text) in key or substance in _allergy_key(x.text)
                           for x in allergies):
                    allergies.append(s.Allergy(text=text, source="analysis"))
    favs = set(c.app.list_favorites(user["id"])) if user["role"] == "doctor" else set()
    visit = c.clinical.visit_info(patient_id)
    return s.PatientDetail(
        id=p["id"], name=patient_name(p), birth_date=p.get("birthDate"), death_date=patient_death_date(p),
        age=age_on(p.get("birthDate")),
        gender=p.get("gender", "unknown"), rc=patient_rc(p), phone=patient_phone(p),
        case_ids=c.clinical.case_ids(patient_id), is_favorite=patient_id in favs,
        admission_reason=c.clinical.admission_reason(case) if case else None, current_encounter_id=current,
        room=visit["room"], ward=visit["ward"], room_number=visit["room_number"],
        latest_plan=visit["latest_plan"], latest_epikriza_day=visit["latest_epikriza_day"],
        overall_grade=c.results.overall_grade(current, user["role"]) if current else s.OverallGrade(tone="unavailable"),
        allergies=allergies,
    )


@router.get("/patients/{patient_id}/consents", response_model=list[s.ConsentItem], tags=["patients"])
def consents(patient_id: str, user=Depends(current_user), c=Depends(container)):
    ensure_patient_access(user, patient_id)
    out = []
    for r in c.clinical.consents(patient_id):
        out.append(s.ConsentItem(
            id=r["id"], title=((r.get("category") or [{}])[0]).get("text") or "Souhlas",
            date=r.get("dateTime"), status={"active": "udělen", "inactive": "odvolán", "rejected": "odmítnut"}.get(r.get("status"), r.get("status", "")),
        ))
    return out


@router.get("/patients/{patient_id}/encounters", response_model=list[s.EncounterSummary], tags=["patients"])
def encounters(patient_id: str, user=Depends(current_user), c=Depends(container)):
    ensure_patient_access(user, patient_id)
    out = []
    for i, e in enumerate(c.clinical.encounters(patient_id)):
        case = c.clinical.case(e["id"])
        period = e.get("period") or {}
        out.append(s.EncounterSummary(
            id=e["id"], case_id=case.case_id if case else e["id"], period_start=period.get("start"), period_end=c.clinical.period_end(e["id"]),
            reason=c.clinical.admission_reason(case) if case else None, operation_name=case.operation_name if case else None,
            is_current=i == 0, overall_grade=c.results.overall_grade(e["id"], user["role"]),
            analysis_state=c.results.analysis_info(e["id"]).state, op_date=c.clinical.op_date(e["id"]),
        ))
    return out


# ---------------------------------------------------------------- encounters


def _encounter_access(c, user, eid: str) -> None:
    if c.clinical.encounter(eid) is None:
        raise HTTPException(404, "Hospitalizace nenalezena.")
    ensure_patient_access(user, c.clinical.patient_of_encounter(eid))


@router.get("/encounters/{encounter_id}/complications", response_model=s.ComplicationsResponse, tags=["encounters"])
def complications(encounter_id: str, user=Depends(current_user), c=Depends(container)):
    _encounter_access(c, user, encounter_id)
    active, rejected = c.results.complications(encounter_id, user["role"])
    info = c.results.analysis_info(encounter_id)
    if user["role"] == "patient":
        info = s.AnalysisInfo(state=info.state, created_at=info.created_at)
    return s.ComplicationsResponse(
        encounter_id=encounter_id, analysis=info, overall_grade=c.results.overall_grade(encounter_id, user["role"]),
        complications=active, rejected=rejected,
    )


@router.get("/encounters/{encounter_id}/timeline", response_model=s.TimelineResponse, tags=["encounters"])
def timeline(encounter_id: str, user=Depends(current_user), c=Depends(container)):
    _encounter_access(c, user, encounter_id)
    return c.results.timeline(encounter_id, user["role"])


@router.get("/encounters/{encounter_id}/days/{day}", response_model=s.DayDetail, tags=["encounters"])
def day_detail(encounter_id: str, day: str, user=Depends(current_user), c=Depends(container)):
    _encounter_access(c, user, encounter_id)
    try:
        d = parse_day_label(day) if day.upper().startswith("D") else int(day)
    except ValueError:
        raise HTTPException(422, "Den ve tvaru D+5, D0, D-2 nebo číslo.")
    return c.results.day_detail(encounter_id, d, user["role"])


@router.get("/encounters/{encounter_id}/operation", response_model=s.OperationView, tags=["encounters"])
def operation(encounter_id: str, user=Depends(current_user), c=Depends(container)):
    _encounter_access(c, user, encounter_id)
    return c.results.operation(encounter_id, user["role"])


@router.get("/encounters/{encounter_id}/medication", response_model=s.MedicationResponse, tags=["encounters"])
def medication(encounter_id: str, user=Depends(current_user), c=Depends(container)):
    _encounter_access(c, user, encounter_id)
    return c.results.medication(encounter_id)


@router.get("/encounters/{encounter_id}/documents/{document_id}", response_model=s.DocumentView, tags=["encounters"])
def document(encounter_id: str, document_id: str, user=Depends(current_user), c=Depends(container)):
    _encounter_access(c, user, encounter_id)
    doc = c.results.document(encounter_id, document_id, user["role"])
    if doc is None:
        raise HTTPException(404, "Dokument nenalezen.")
    return doc


@router.get("/documents/{document_id}", response_model=s.DocumentView, tags=["encounters"])
def document_by_id(document_id: str, user=Depends(current_user), c=Depends(container)):
    for rt in ("DocumentReference", "DiagnosticReport", "AllergyIntolerance"):
        r = c.fhir.get(rt, document_id)
        if r:
            ctx = r.get("context") or {}
            enc = (ctx.get("encounter") or [{}])[0].get("reference") if ctx else (r.get("encounter") or {}).get("reference")
            if enc:
                return document(enc.removeprefix("Encounter/"), document_id, user, c)
    raise HTTPException(404, "Dokument nenalezen.")


def _visit_note_view(c, encounter_id: str, date: str, note: dict | None) -> s.VisitNote:
    author = c.app.get_user(note["by"]) if note and note.get("by") else None
    return s.VisitNote(
        encounter_id=encounter_id,
        date=date,
        text=note["text"] if note else "",
        updated_at=note.get("at") if note else None,
        updated_by=(author["display_name"] if author else note.get("by")) if note else None,
    )


@router.get("/encounters/{encounter_id}/visit-note", response_model=s.VisitNote, tags=["encounters"])
def visit_note(
    encounter_id: str,
    date: str = Query(..., description="YYYY-MM-DD"),
    user=Depends(require_roles(*READERS)),
    c=Depends(container),
):
    _encounter_access(c, user, encounter_id)
    try:
        date_type.fromisoformat(date)
    except ValueError:
        raise HTTPException(422, "Datum ve tvaru YYYY-MM-DD.")
    return _visit_note_view(c, encounter_id, date, c.app.latest_visit_note(encounter_id, date))


@router.put("/encounters/{encounter_id}/visit-note", response_model=s.VisitNote, tags=["encounters"])
def save_visit_note(
    encounter_id: str,
    body: s.VisitNoteRequest,
    user=Depends(require_roles(*DOCTOR)),
    c=Depends(container),
):
    _encounter_access(c, user, encounter_id)
    try:
        date_type.fromisoformat(body.date)
    except ValueError:
        raise HTTPException(422, "Datum ve tvaru YYYY-MM-DD.")
    note = c.app.save_visit_note(encounter_id, body.date, body.text, user["id"])
    return _visit_note_view(c, encounter_id, body.date, note)


@router.get("/encounters/{encounter_id}/daily-record", response_model=s.DailyRecord, tags=["encounters"])
def daily_record(
    encounter_id: str,
    date: str | None = Query(None, description="YYYY-MM-DD; default = clinical today of the hospitalization"),
    user=Depends(require_roles(*READERS)),
    c=Depends(container),
):
    """Today's record: draft, saved document and yesterday's record to paste (documentation/denni_zaznam.md)."""
    _encounter_access(c, user, encounter_id)
    try:
        if date:
            date_type.fromisoformat(date)
    except ValueError:
        raise HTTPException(422, "Datum ve tvaru YYYY-MM-DD.")
    view = c.daily.view(encounter_id, date)
    if view is None:
        raise HTTPException(404, "Hospitalizace nemá datum operace.")
    return view


@router.post("/encounters/{encounter_id}/daily-record", response_model=s.DailyRecord, tags=["encounters"])
def save_daily_record(
    encounter_id: str,
    body: s.DailyRecordRequest,
    user=Depends(require_roles(*DOCTOR)),
    c=Depends(container),
):
    """Save today's record into the documentation (FHIR DocumentReference INP.Epikriza)."""
    _encounter_access(c, user, encounter_id)
    try:
        if body.date:
            date_type.fromisoformat(body.date)
        return c.daily.save(encounter_id, body.date, body.text, user)
    except ValueError as exc:
        raise HTTPException(422, str(exc) or "Datum ve tvaru YYYY-MM-DD.")


# ---------------------------------------------------------------- review


def _review(c, key: str, user: dict, action: str, **kw) -> s.Complication:
    try:
        _, view = c.review.act(key, user, action, **kw)
    except ReviewError as exc:
        raise HTTPException(exc.status, exc.message)
    c.stats.invalidate()  # management statistics use the reviewed Clavien–Dindo grades
    return view


@router.post("/complications/{complication_id}/confirm", response_model=s.Complication, tags=["review"])
def confirm(complication_id: str, body: s.ConfirmRequest | None = None, user=Depends(require_roles(*DOCTOR)), c=Depends(container)):
    return _review(c, complication_id, user, "confirm", grade=body.grade if body else None)


@router.post("/complications/{complication_id}/reject", response_model=s.Complication, tags=["review"])
def reject(complication_id: str, body: s.RejectRequest, user=Depends(require_roles(*DOCTOR)), c=Depends(container)):
    return _review(c, complication_id, user, "reject", reason_code=body.reason_code, reason_text=body.reason_text)


@router.post("/complications/{complication_id}/regrade", response_model=s.Complication, tags=["review"])
def regrade(complication_id: str, body: s.RegradeRequest, user=Depends(require_roles(*DOCTOR)), c=Depends(container)):
    return _review(c, complication_id, user, "regrade", grade=body.grade, reason_code=body.reason_code, reason_text=body.reason_text)


@router.post("/complications/{complication_id}/citations/{citation_id}/remove", response_model=s.Complication, tags=["review"])
def remove_citation(complication_id: str, citation_id: str, body: s.CitationReviewRequest | None = None,
                    user=Depends(require_roles(*DOCTOR)), c=Depends(container)):
    """Physician marks an AI citation as not relevant. Stored as a review action (+ FHIR Provenance);
    it also hides the same text span in later re-analyses of the hospitalization."""
    return _review(c, complication_id, user, "remove_citation", citation_id=citation_id,
                   reason_text=body.reason_text if body else None)


@router.post("/complications/{complication_id}/citations/{citation_id}/restore", response_model=s.Complication, tags=["review"])
def restore_citation(complication_id: str, citation_id: str, user=Depends(require_roles(*DOCTOR)), c=Depends(container)):
    return _review(c, complication_id, user, "restore_citation", citation_id=citation_id)


@router.post("/complications/{complication_id}/undo", response_model=s.Complication, tags=["review"])
def undo(complication_id: str, user=Depends(require_roles(*DOCTOR)), c=Depends(container)):
    return _review(c, complication_id, user, "undo")


# ---------------------------------------------------------------- analyses and imports


def _job(j: dict) -> s.AnalysisJob:
    return s.AnalysisJob(**{k: j.get(k) for k in s.AnalysisJob.model_fields})


@router.post("/encounters/{encounter_id}/analyses", response_model=s.AnalysisJob, status_code=202, tags=["analyses"])
def start_analysis(encounter_id: str, body: s.AnalysisRequest | None = None, user=Depends(require_roles(*DOCTOR)), c=Depends(container)):
    if c.clinical.encounter(encounter_id) is None:
        raise HTTPException(404, "Hospitalizace nenalezena.")
    return _job(c.jobs.submit_analysis(encounter_id, body.mode if body else None))


@router.get("/analyses/{job_id}", response_model=s.AnalysisJob, tags=["analyses"])
def analysis_job(job_id: str, user=Depends(require_roles(*READERS)), c=Depends(container)):
    j = c.app.get_job(job_id)
    if j is None:
        raise HTTPException(404, "Úloha nenalezena.")
    return _job(j)


def _import(r: dict) -> s.ImportRecord:
    return s.ImportRecord(**{k: r.get(k) for k in s.ImportRecord.model_fields})


@router.post("/imports", response_model=s.ImportResponse, status_code=202, tags=["imports"])
async def upload(files: list[UploadFile] = File(...), user=Depends(require_roles("admin", "doctor")), c=Depends(container)):
    out = []
    for f in files:
        data = await f.read()
        if not data.lstrip().startswith(b"<"):
            raise HTTPException(422, f"{f.filename}: není XML.")
        out.append(_import(c.jobs.submit_import(f.filename or "upload.xml", data)))
    return s.ImportResponse(imports=out)


@router.get("/imports/{import_id}", response_model=s.ImportRecord, tags=["imports"])
def import_status(import_id: str, user=Depends(require_roles("admin", "doctor")), c=Depends(container)):
    r = c.app.get_import(import_id)
    if r is None:
        raise HTTPException(404, "Import nenalezen.")
    return _import(r)


# ---------------------------------------------------------------- management statistics


@router.get("/stats/pancreas-resections", response_model=s.IndicatorTable, tags=["stats"])
def pancreas_resections(
    group_by: str = Query("department", pattern="^(department|operation|operator)$",
                          description="řádky podle oddělení (s rozpadem na operatéry), typu výkonu nebo lékaře"),
    year_from: int | None = Query(None, ge=1900, le=2100),
    year_to: int | None = Query(None, ge=1900, le=2100),
    user=Depends(require_roles(*MANAGEMENT)),
    c=Depends(container),
):
    """VUK_CHI_003_21 – 90denní mortalita po resekci pankreatu, porovnání výstupů dle oddělení."""
    if year_from is not None and year_to is not None and year_from > year_to:
        raise HTTPException(422, "Rok od musí být menší nebo roven roku do.")
    return c.stats.table(group_by, year_from, year_to)
