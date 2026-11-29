"""Read model over the FHIR repository: patients, encounters, case documents."""

from __future__ import annotations

import re
import threading
import time
import unicodedata
from datetime import date, datetime, timedelta

from cdc_harness.case import PSEUDONYM_SYSTEM, CaseDocument, CaseInput, case_from_bundle, identifier_value

RC_SYSTEM = "https://mezi-radky.duckdns.org/fhir/sid/rodne-cislo"
CLINICAL_TYPES = ("DocumentReference", "DiagnosticReport", "MedicationRequest", "Procedure", "Condition")
SNOMED_NO_ALLERGY = "716186003"

DOC_TYPE_LABELS = {
    "INP.Epikriza": "Epikríza",
    "INP.ZaverecnaZprava": "Závěrečná zpráva",
    "INP.PrijmaciZprava": "Přijímací zpráva",
    "INP.HospZprava": "Hospitalizační zpráva",
    "OPE.Protokol": "Operační protokol",
    "AMB.Zaznam": "Ambulantní záznam",
    "AMB.Karta": "Ambulantní karta",
    "PAC.Anamneza": "Anamnéza",
    "PAC.Alergie": "Alergie",
    "RIS.Nalez": "Radiologický nález",
    "RIS.Vysetreni": "Radiologické vyšetření",
    "RIS.Zadanka": "Žádanka RDG",
    "LAB.Metoda": "Laboratoř",
    "LAB.Zadanka": "Žádanka LAB",
    "RCP.Lek": "eRecept",
    "RCP.Hlavicka": "eRecept – hlavička",
}


def doc_type_label(t: str) -> str:
    return DOC_TYPE_LABELS.get(t, t)


def fold(text: str) -> str:
    """Lowercase without diacritics (search is diacritics-insensitive)."""
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")


def allergy_key(text: str) -> str:
    """Allergy text for comparison: folded, dashes/punctuation/spaces unified ("jód - kopřivka" == "Jód – kopřivka")."""
    return " ".join(re.sub(r"[^\w]+", " ", fold(text)).split())


_AI_RESOURCE_ID = re.compile(r"^an-[0-9a-f]+-")


def is_ai_generated(resource: dict) -> bool:
    """Resource written by the analysis' FHIR mirror (tag, or an id of the form ``an-<hex>-…``)."""
    tags = (resource.get("meta") or {}).get("tag", [])
    return any(t.get("code") == "ai-generated" for t in tags) or bool(_AI_RESOURCE_ID.match(resource.get("id", "")))


def patient_name(p: dict) -> str:
    for n in p.get("name", []):
        if n.get("text"):
            return n["text"]
        parts = n.get("given", []) + ([n["family"]] if n.get("family") else [])
        if parts:
            return " ".join(parts)
    return pseudonym(p) or p["id"]


def pseudonym(resource: dict) -> str | None:
    return identifier_value(resource, PSEUDONYM_SYSTEM)


def patient_rc(p: dict) -> str | None:
    return identifier_value(p, RC_SYSTEM)


def patient_phone(p: dict) -> str | None:
    return next((t["value"] for t in p.get("telecom", []) if t.get("system") == "phone"), None)


def age_on(birth: str | None, today: date | None = None) -> int | None:
    if not birth:
        return None
    b = date.fromisoformat(birth[:10])
    t = today or date.today()
    return t.year - b.year - ((t.month, t.day) < (b.month, b.day))


def patient_death_date(p: dict) -> str | None:
    """Death date from FHIR Patient (``deceasedDateTime``), if documented."""
    value = p.get("deceasedDateTime")
    return value[:10] if isinstance(value, str) and value else None


# Epikríza contains the ward / room and the plan for the next day. The source
# documents are exactly "Pobyt: <room>. Plán: <text>." (see MOBILE_SPEC.md).
_ROOM_RE = re.compile(r"Pobyt:\s*([^.;\n]+)", re.IGNORECASE)
_PLAN_RE = re.compile(r"Pl[aá]n:\s*([^\n]+)", re.IGNORECASE)


def latest_epikriza(case: CaseInput) -> CaseDocument | None:
    """Newest Epikríza (D+max) with text; fallback to any document with "Pobyt:"."""
    docs = [d for d in case.documents if d.has_text and "epikr" in fold(d.doc_type)]
    if not docs:
        docs = [d for d in case.documents if d.has_text and _ROOM_RE.search(d.content)]
    if not docs:
        return None
    return max(
        docs,
        key=lambda d: (
            d.day if d.day is not None else -10**9,
            d.rel_time.sort_key if d.rel_time else (0, 0),
            d.order,
        ),
    )


def parse_room(text: str | None) -> str | None:
    """Last ``Pobyt:`` value in the document (room / ward name)."""
    if not text:
        return None
    matches = _ROOM_RE.findall(text)
    return matches[-1].strip().rstrip(".,;") if matches else None


def parse_ward(room: str | None) -> str | None:
    """Normalize the ward from the free-text ``Pobyt`` value."""
    if not room:
        return None
    r = fold(room)
    if "jip" in r:
        return "JIP"
    if "aro" in r:
        return "ARO"
    if "orim" in r:
        return "ORIM"
    if "standard" in r:
        return "standardní oddělení"
    return room.strip() or None


_ROOM_NUMBER_RE = re.compile(r"(?:pokoj|lůžko|ložko|room)\s*([0-9]+[A-Za-z]?)", re.IGNORECASE)


def parse_room_number(room: str | None) -> str | None:
    """Room number if the ``Pobyt`` text contains one (e.g. "JIP, pokoj 12")."""
    if not room:
        return None
    m = _ROOM_NUMBER_RE.search(room)
    if m:
        return m.group(1)
    # Fallback for "standardní oddělení 12"; avoid dates/other long numbers.
    m = re.search(r"\b(\d{1,4}[A-Za-z]?)\b", room)
    return m.group(1) if m else None


def parse_plan(text: str | None) -> str | None:
    """Last ``Plán:`` value in the document, without the trailing punctuation."""
    if not text:
        return None
    matches = _PLAN_RE.findall(text)
    return matches[-1].strip().rstrip(".,;") if matches else None


def format_icd(code: str | None) -> str | None:
    if not code:
        return None
    return code if "." in code or len(code) <= 3 else f"{code[:3]}.{code[3:]}"


class ClinicalService:
    #: How long the patient/encounter indexes are reused (FHIR searches are expensive,
    #: listing 500 patients must not do 500 follow-up requests). Imports invalidate.
    CACHE_TTL_SECONDS = 60.0

    def __init__(self, fhir):
        self.fhir = fhir
        self._case_cache: dict[str, CaseInput] = {}
        self._lock = threading.Lock()
        self._patients: list[dict] | None = None
        self._patients_by_id: dict[str, dict] = {}
        self._patients_at = 0.0
        self._encounters: dict[str, list[dict]] | None = None
        self._encounters_at = 0.0
        self._visit_cache: dict[str, dict] = {}

    def _fresh(self, at: float) -> bool:
        return at > 0 and (time.monotonic() - at) < self.CACHE_TTL_SECONDS

    # ---- patients
    def patients(self) -> list[dict]:
        with self._lock:
            if self._patients is not None and self._fresh(self._patients_at):
                return list(self._patients)
        patients = sorted(self.fhir.search("Patient"), key=lambda p: fold(patient_name(p)))
        with self._lock:
            self._patients = patients
            self._patients_by_id = {p["id"]: p for p in patients}
            self._patients_at = time.monotonic()
        return list(patients)

    def _cached_patient(self, pid: str) -> dict | None:
        with self._lock:
            if self._patients is None or not self._fresh(self._patients_at):
                return None
            return self._patients_by_id.get(pid)

    def patient(self, pid: str) -> dict | None:
        cached = self._cached_patient(pid)
        return cached if cached is not None else self.fhir.get("Patient", pid)

    def search(self, q: str) -> list[dict]:
        """Prefix match on name parts, RČ (with or without slash), patient ID or case ID."""
        qf = fold(q.strip()).replace("/", "")
        if not qf:
            return []
        out = []
        for p in self.patients():
            name_parts = fold(patient_name(p)).split()
            rc = (patient_rc(p) or "").replace("/", "")
            ids = [fold(p["id"])] + [fold(c) for c in self.case_ids(p["id"])]
            tokens = qf.split()
            if all(any(part.startswith(t) for part in name_parts) for t in tokens) or (
                rc and rc.startswith(qf)
            ) or any(i.startswith(qf) for i in ids):
                out.append(p)
        return out

    # ---- encounters
    def _encounter_index(self) -> dict[str, list[dict]]:
        """All encounters grouped by patient (one FHIR search instead of N)."""
        with self._lock:
            if self._encounters is not None and self._fresh(self._encounters_at):
                return self._encounters
        index: dict[str, list[dict]] = {}
        for enc in self.fhir.search("Encounter"):
            pid = (enc.get("subject") or {}).get("reference", "").removeprefix("Patient/")
            if pid:
                index.setdefault(pid, []).append(enc)
        for encs in index.values():
            encs.sort(key=lambda e: (e.get("period") or {}).get("start", ""), reverse=True)
        with self._lock:
            self._encounters = index
            self._encounters_at = time.monotonic()
        return index

    def encounters(self, pid: str) -> list[dict]:
        return list(self._encounter_index().get(pid, []))

    def encounter(self, eid: str) -> dict | None:
        return self.fhir.get("Encounter", eid)

    def case_ids(self, pid: str) -> list[str]:
        out = []
        for e in self.encounters(pid):
            cid = pseudonym(e)
            if cid:
                out.append(cid)
        if not out:
            p = self.patient(pid)
            if p and pseudonym(p):
                out.append(pseudonym(p))
        return out

    def patient_of_encounter(self, eid: str) -> str | None:
        enc = self.encounter(eid)
        if not enc:
            return None
        return (enc.get("subject") or {}).get("reference", "").removeprefix("Patient/") or None

    def visit_info(self, pid: str) -> dict:
        """Ward/room and plan from the newest Epikríza of the current hospitalization."""
        encs = self.encounters(pid)
        if not encs:
            return {
                "room": None,
                "ward": None,
                "room_number": None,
                "latest_plan": None,
                "latest_epikriza_day": None,
            }
        eid = encs[0]["id"]
        with self._lock:
            cached = self._visit_cache.get(eid)
        if cached is not None:
            return dict(cached)
        case = self.case(eid)
        doc = latest_epikriza(case) if case else None
        room = parse_room(doc.content) if doc else None
        info = {
            "room": room,
            "ward": parse_ward(room),
            "room_number": parse_room_number(room),
            "latest_plan": parse_plan(doc.content) if doc else None,
            "latest_epikriza_day": doc.day if doc else None,
        }
        with self._lock:
            self._visit_cache[eid] = info
        return dict(info)

    def case(self, eid: str) -> CaseInput | None:
        """Assemble the case of one encounter from the FHIR store (cached)."""
        with self._lock:
            if eid in self._case_cache:
                return self._case_cache[eid]
        enc = self.encounter(eid)
        if enc is None:
            return None
        pid = self.patient_of_encounter(eid)
        patient = self.patient(pid) if pid else None
        resources = [r for r in ([patient] if patient else []) + [enc]]
        for rt in CLINICAL_TYPES:
            resources += self.fhir.search(rt, encounter=f"Encounter/{eid}")
        # FHIR R4 has no "encounter" search parameter on AllergyIntolerance -> by patient, filter here
        if pid:
            resources += [
                a for a in self.fhir.search("AllergyIntolerance", patient=f"Patient/{pid}")
                if (a.get("encounter") or {}).get("reference") == f"Encounter/{eid}"
            ]
        case = case_from_bundle({"entry": [{"resource": r} for r in resources]})
        with self._lock:
            self._case_cache[eid] = case
        return case

    def op_date(self, eid: str) -> str | None:
        """Calendar date of D+0 (day of the operation) as ISO ``YYYY-MM-DD``.

        Every resource keeps its relative time ``D±N``; the absolute admission time is in
        ``Encounter.period.start``, so D+0 = admission date − admission day. Frontends use it to
        show real dates instead of D±N (documentation/demo_dataset.md).
        """
        case = self.case(eid)
        enc = self.encounter(eid) or {}
        start = (enc.get("period") or {}).get("start")
        if case is None or not start or case.admission is None:
            return None
        try:
            admitted = datetime.fromisoformat(start.replace("Z", "+00:00")).date() if "T" in start else date.fromisoformat(start[:10])
        except ValueError:
            return None
        return (admitted - timedelta(days=case.admission.day)).isoformat()

    def period_end(self, eid: str) -> str | None:
        """End of the whole hospitalization (``case.discharge``) as an ISO date/time.

        ``Encounter.period.end`` comes from the operation header and ends only the operating
        ward's segment (e.g. the day of a transfer to ICU), see ``hospital_discharge``.
        """
        enc = self.encounter(eid) or {}
        end = (enc.get("period") or {}).get("end")
        case = self.case(eid)
        op = self.op_date(eid)
        if case is None or case.discharge is None or op is None:
            return end
        day = date.fromisoformat(op) + timedelta(days=case.discharge.day)
        if end and end[:10] == day.isoformat():
            return end
        if case.discharge.minutes is None:
            return day.isoformat()
        hh, mm = divmod(case.discharge.minutes, 60)
        tz = end[19:] if end and len(end) > 19 and end[19] in "+-Z" else ""
        return f"{day.isoformat()}T{hh:02d}:{mm:02d}:00{tz}"

    def invalidate(self, eid: str | None = None) -> None:
        with self._lock:
            if eid is None:
                self._case_cache.clear()
                self._visit_cache.clear()
            else:
                self._case_cache.pop(eid, None)
                self._visit_cache.pop(eid, None)
            # a new/updated encounter can also change the patient/encounter lists
            self._patients = None
            self._patients_by_id = {}
            self._patients_at = 0.0
            self._encounters = None
            self._encounters_at = 0.0

    def record_allergies(self, pid: str) -> list[str]:
        """Allergies from the patient's record – without the AI copies of the analysis (FHIR mirror)."""
        out: list[str] = []
        for a in self.fhir.search("AllergyIntolerance", patient=f"Patient/{pid}"):
            if is_ai_generated(a):
                continue
            codes = {c.get("code") for c in (a.get("code") or {}).get("coding", [])}
            text = (a.get("code") or {}).get("text", "").strip()
            if SNOMED_NO_ALLERGY in codes or not text or fold(text) in ("neguje", "nema", "bez alergii"):
                continue
            if all(allergy_key(text) != allergy_key(x) for x in out):
                out.append(text)
        return out

    def consents(self, pid: str) -> list[dict]:
        return self.fhir.search("Consent", patient=f"Patient/{pid}")

    def admission_reason(self, case: CaseInput) -> str | None:
        dg = case.diagnosis_text
        code = format_icd(case.diagnosis_code)
        parts = []
        if dg:
            parts.append(f"{dg} ({code})" if code else dg)
        elif code:
            parts.append(code)
        if case.operation_name:
            parts.append(case.operation_name)
        return " – ".join(parts) or None
