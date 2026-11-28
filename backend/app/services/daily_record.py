"""Today's record of a hospitalization (denní záznam / epikríza) – documentation/denni_zaznam.md.

Workflow: the doctor writes a draft (visit note, mobile or web), can paste yesterday's record
into it, edits it and saves it into the documentation. Saving creates a FHIR
``DocumentReference`` of type ``INP.Epikriza`` shaped like the parser's output (text in the
attachment, absolute date + relative ``D±N`` in the ``source-relative-datetime`` extension),
so the new day shows up in the timeline, the documents, the LLM analysis and the statistics.

One document per encounter and day (deterministic id): saving again the same day writes a new
version of the same resource – FHIR keeps the history, nothing is overwritten or deleted.
"""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from cdc_harness.case import EXT_META, EXT_REL, canonical_url

TZ = ZoneInfo("Europe/Prague")
DOC_TYPE = "INP.Epikriza"
DOC_TYPE_SYSTEM = "https://mezi-radky.duckdns.org/fhir/CodeSystem/typ-dokumentu"  # same as the parser
TAG_SYSTEM = "https://mezi-radky.duckdns.org/fhir/CodeSystem/data-origin"
APP_NOTE = "zapsáno v aplikaci"  # source-metadata note -> CaseDocument.note marks app-entered records
EXT_AUTHOR = "https://mezi-radky.duckdns.org/fhir/StructureDefinition/app-author"
EXT_SAVED_AT = "https://mezi-radky.duckdns.org/fhir/StructureDefinition/app-saved-at"  # real time of saving (UTC)


def rel_label(day: int, t: datetime) -> str:
    sign = "+" if day >= 0 else "-"
    return f"D{sign}{abs(day)} {t.strftime('%H:%M:%S')}"


def document_id(eid: str, day: date) -> str:
    return f"doc-app-{re.sub(r'[^A-Za-z0-9-]', '-', eid)}-{day.strftime('%Y%m%d')}"


@dataclass(slots=True)
class ClinicalDay:
    date: date
    day: int
    simulated: bool


class DailyRecordService:
    def __init__(self, fhir, clinical, app, results, stats=None):
        self.fhir = fhir
        self.clinical = clinical
        self.app = app
        self.results = results
        self.stats = stats

    # ------------------------------------------------------------------ dates

    def _op_date(self, eid: str) -> date | None:
        op = self.clinical.op_date(eid)
        return date.fromisoformat(op) if op else None

    def clinical_today(self, eid: str, now: datetime | None = None) -> ClinicalDay | None:
        """Today's date for the record of this hospitalization.

        Real today while the patient is hospitalized (or the discharge is unknown). For a
        finished hospitalization (demo data from past years) the day after the last imported
        epicrisis is used instead (``simulated``) – stable, because records written in the
        application are not counted.
        """
        op = self._op_date(eid)
        case = self.clinical.case(eid)
        if op is None or case is None:
            return None
        today = (now or datetime.now(TZ)).astimezone(TZ).date()
        adm = op + timedelta(days=case.admission.day) if case.admission else None
        dis = op + timedelta(days=case.discharge.day) if case.discharge else None
        if (adm is None or adm <= today) and (dis is None or today <= dis):
            return ClinicalDay(today, (today - op).days, False)
        imported = [d.day for d in case.documents if d.doc_type == DOC_TYPE and d.day is not None and d.note != APP_NOTE]
        if imported:
            day = max(imported) + 1
        elif case.discharge:
            day = case.discharge.day
        else:
            day = 0
        return ClinicalDay(op + timedelta(days=day), day, True)

    def resolve_day(self, eid: str, iso: str | None) -> ClinicalDay | None:
        if not iso:
            return self.clinical_today(eid)
        op = self._op_date(eid)
        if op is None:
            return None
        d = date.fromisoformat(iso)
        today = self.clinical_today(eid)
        return ClinicalDay(d, (d - op).days, bool(today and today.simulated and today.date == d))

    # ------------------------------------------------------------------ records

    def previous_record(self, eid: str, day: int) -> dict | None:
        """The latest epicrisis before ``day`` (imported or written in the app)."""
        case = self.clinical.case(eid)
        if case is None:
            return None
        docs = [d for d in case.documents if d.doc_type == DOC_TYPE and d.has_text and d.day is not None and d.day < day]
        if not docs:
            return None
        doc = max(docs, key=lambda d: (d.day, d.rel_time.minutes if d.rel_time and d.rel_time.minutes is not None else 0, d.order))
        op = self._op_date(eid)
        return {
            "text": doc.content,
            "day": doc.day,
            "date": (op + timedelta(days=doc.day)).isoformat() if op else None,
            "document_id": doc.id.removeprefix("DocumentReference/"),
            "written_in_app": doc.note == APP_NOTE,
        }

    def saved_record(self, eid: str, day: date) -> dict | None:
        res = self.fhir.get("DocumentReference", document_id(eid, day))
        if not res or res.get("status") == "entered-in-error":
            return None
        att = (res.get("content") or [{}])[0].get("attachment") or {}
        text = base64.b64decode(att["data"]).decode("utf-8") if att.get("data") else ""
        ext = {canonical_url(e.get("url")): e for e in res.get("extension", [])}
        author = (ext.get(EXT_AUTHOR) or {}).get("valueString")
        saved_at = (ext.get(EXT_SAVED_AT) or {}).get("valueDateTime")
        return {
            "document_id": res["id"],
            "text": text,
            "saved_at": saved_at or att.get("creation") or res.get("date"),
            "saved_by": author or ((res.get("author") or [{}])[0].get("display")),
            "version": (res.get("meta") or {}).get("versionId"),
        }

    def view(self, eid: str, iso: str | None = None) -> dict | None:
        cd = self.resolve_day(eid, iso)
        if cd is None:
            return None
        key = cd.date.isoformat()
        draft = self.app.latest_visit_note(eid, key)
        saved = self.saved_record(eid, cd.date)
        author = self.app.get_user(draft["by"]) if draft and draft.get("by") else None
        text = draft["text"] if draft else (saved["text"] if saved else "")
        return {
            "encounter_id": eid,
            "date": key,
            "day": cd.day,
            "simulated": cd.simulated,
            "text": text,
            "draft_updated_at": draft.get("at") if draft else None,
            "draft_updated_by": (author["display_name"] if author else draft.get("by")) if draft else None,
            "saved": saved,
            "saved_differs": bool(saved and draft and draft["text"] != saved["text"]),
            "previous": self.previous_record(eid, cd.day),
            "analysis_outdated": self._analysis_outdated(eid, saved),
        }

    def _analysis_outdated(self, eid: str, saved: dict | None) -> bool:
        if not saved or not saved.get("saved_at"):
            return False
        info = self.results.analysis_info(eid)
        if info.state != "done" or not info.created_at:
            return False
        try:
            done = datetime.fromisoformat(info.created_at.replace("Z", "+00:00"))
            at = datetime.fromisoformat(saved["saved_at"].replace("Z", "+00:00"))
        except ValueError:
            return False
        if done.tzinfo is None:
            done = done.replace(tzinfo=timezone.utc)
        return at > done

    def save(self, eid: str, iso: str | None, text: str, user: dict, now: datetime | None = None) -> dict:
        """Save today's record into the documentation (FHIR) and as the latest draft."""
        cd = self.resolve_day(eid, iso)
        if cd is None:
            raise ValueError("Hospitalizace nemá datum operace – záznam nelze zařadit ke dni.")
        enc = self.clinical.encounter(eid) or {}
        pid = self.clinical.patient_of_encounter(eid)
        when = datetime.combine(cd.date, (now or datetime.now(TZ)).astimezone(TZ).time().replace(microsecond=0), TZ)
        rel = rel_label(cd.day, when)
        stamp = when.isoformat()
        doc = {
            "resourceType": "DocumentReference",
            "id": document_id(eid, cd.date),
            "meta": {"tag": [{"system": TAG_SYSTEM, "code": "app-entered", "display": APP_NOTE}]},
            "status": "current",
            "docStatus": "final",
            "type": {"coding": [{"system": DOC_TYPE_SYSTEM, "code": DOC_TYPE}], "text": DOC_TYPE},
            "subject": {"reference": f"Patient/{pid}"} if pid else None,
            "date": stamp,
            "author": [{"display": user.get("display_name") or user.get("login") or user["id"]}],
            "description": "Denní záznam (epikríza) zapsaný v aplikaci",
            "content": [{"attachment": {
                "title": DOC_TYPE, "contentType": "text/plain",
                "data": base64.b64encode(text.encode("utf-8")).decode("ascii"), "creation": stamp,
            }}],
            "context": {"encounter": [{"reference": f"Encounter/{enc.get('id', eid)}"}], "period": {"start": stamp, "end": stamp}},
            "extension": [
                {"url": EXT_META, "extension": [
                    {"url": "attributes", "extension": [
                        {"url": "TypDokumentu", "valueString": DOC_TYPE},
                        {"url": "Reason", "valueString": "app-entered"},
                        {"url": "DateStart", "valueString": rel},
                        {"url": "DateEnd", "valueString": rel},
                    ]},
                    {"url": "note", "valueString": APP_NOTE},
                ]},
                {"url": EXT_REL, "extension": [
                    {"url": "DateStart", "valueString": rel},
                    {"url": "DateEnd", "valueString": rel},
                    {"url": "DateTimeofDocument", "valueString": rel},
                ]},
                {"url": EXT_AUTHOR, "valueString": user.get("display_name") or user["id"]},
                {"url": EXT_SAVED_AT, "valueDateTime": (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
                    .replace(microsecond=0).isoformat().replace("+00:00", "Z")},
            ],
        }
        if doc["subject"] is None:
            del doc["subject"]
        self.fhir.put(doc)
        self.app.save_visit_note(eid, cd.date.isoformat(), text, user["id"])
        self.clinical.invalidate(eid)
        if self.stats is not None:
            self.stats.invalidate()
        return self.view(eid, cd.date.isoformat())
