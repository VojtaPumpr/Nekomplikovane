"""Read model over the FHIR repository: patients, encounters, case documents."""

from __future__ import annotations

import threading
import time
import unicodedata
from datetime import date

from cdc_harness.case import PSEUDONYM_SYSTEM, CaseInput, case_from_bundle

RC_SYSTEM = "https://mezi-radky.cz/fhir/sid/rodne-cislo"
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


def patient_name(p: dict) -> str:
    for n in p.get("name", []):
        if n.get("text"):
            return n["text"]
        parts = n.get("given", []) + ([n["family"]] if n.get("family") else [])
        if parts:
            return " ".join(parts)
    return pseudonym(p) or p["id"]


def pseudonym(resource: dict) -> str | None:
    return next((i["value"] for i in resource.get("identifier", []) if i.get("system") == PSEUDONYM_SYSTEM), None)


def patient_rc(p: dict) -> str | None:
    return next((i["value"] for i in p.get("identifier", []) if i.get("system") == RC_SYSTEM), None)


def patient_phone(p: dict) -> str | None:
    return next((t["value"] for t in p.get("telecom", []) if t.get("system") == "phone"), None)


def age_on(birth: str | None, today: date | None = None) -> int | None:
    if not birth:
        return None
    b = date.fromisoformat(birth[:10])
    t = today or date.today()
    return t.year - b.year - ((t.month, t.day) < (b.month, b.day))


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

    def invalidate(self, eid: str | None = None) -> None:
        with self._lock:
            if eid is None:
                self._case_cache.clear()
            else:
                self._case_cache.pop(eid, None)
            # a new/updated encounter can also change the patient/encounter lists
            self._patients = None
            self._patients_by_id = {}
            self._patients_at = 0.0
            self._encounters = None
            self._encounters_at = 0.0

    def record_allergies(self, pid: str) -> list[str]:
        out = []
        for a in self.fhir.search("AllergyIntolerance", patient=f"Patient/{pid}"):
            codes = {c.get("code") for c in (a.get("code") or {}).get("coding", [])}
            text = (a.get("code") or {}).get("text", "").strip()
            if SNOMED_NO_ALLERGY in codes or not text or fold(text) in ("neguje", "nema", "bez alergii"):
                continue
            if text not in out:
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
