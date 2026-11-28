"""Facts about one hospitalization with a pancreatic resection (input of the indicator table).

Everything here is deterministic and works on FHIR resources plus the assembled
:class:`CaseInput` (documents and medication). No LLM is called; Clavien–Dindo
complications enter only in their reviewed state (``ComplicationLite``).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable

import yaml

from cdc_harness.case import CaseInput, _rel_values
from cdc_harness.timeutil import parse_rel

CONFIG_PATH = Path(__file__).resolve().parents[3] / "rules" / "vuk_chi_003_21.yaml"
GRADE_ORDER = {"I": 1, "II": 2, "IIIa": 3, "IIIb": 4, "IVa": 5, "IVb": 6, "V": 7}
TNM_KEYS = ("1", "2", "3", "4", "unknown", "missing")


def load_config(path: Path | None = None) -> dict:
    with open(path or CONFIG_PATH, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", (text or "").lower()) if unicodedata.category(c) != "Mn")


@dataclass(slots=True)
class ComplicationLite:
    """A Clavien–Dindo complication after review (rejected ones are not passed in)."""

    grade: str | None  # single grade when certain / confirmed / regraded
    certain: bool
    day: int
    status: str  # ai_certain | ai_suspected | confirmed | regraded


@dataclass(slots=True)
class CaseFacts:
    case_id: str
    encounter_id: str
    patient_id: str
    department: str
    operator: str | None  # operating surgeon of the primary resection (Procedure.performer "operatér")
    start: str  # encounter start (ISO), orders hospitalizations of one patient
    year: int | None
    procedure_type: str | None  # DTP | TPD | LP | HPD | CR
    procedure_name: str
    laparoscopic: bool
    age: float | None
    male: bool | None
    los_days: float | None
    death_90: bool
    death_hospital: bool
    death_day: int | None
    followup_days: int | None  # days after the operation covered by documentation
    surgical_complication: bool
    other_complication: bool
    dg_c25: bool
    dg_c: bool
    chemotherapy: bool
    radiotherapy: bool
    diabetes: bool
    anticoagulants: bool
    hypertension: bool
    tnm: str  # 1..4 | unknown | missing
    cdc_grade: str | None  # highest certain Clavien–Dindo grade ("0" = none)
    cdc_pending: bool  # suspected complications waiting for review
    analysed: bool
    sources: dict[str, str] = field(default_factory=dict)  # which source decided (audit)


@dataclass(slots=True)
class Exclusion:
    case_id: str
    reason: str  # not_resection | acute_pancreatitis | readmission


# ---------------------------------------------------------------- helpers


def _codes(resources: Iterable[dict]) -> list[tuple[str, int | None]]:
    out = []
    for r in resources:
        rel = _rel_values(r)
        t = parse_rel(rel.get("DateTimeofDocument")) or parse_rel(rel.get("DateStart"))
        for c in (r.get("code") or {}).get("coding", []):
            code = (c.get("code") or "").replace(".", "").upper()
            if code:
                out.append((code, t.day if t else None))
    return out


def _has_prefix(codes: Iterable[str], prefixes: Iterable[str]) -> bool:
    prefixes = [p.replace(".", "").upper() for p in prefixes]
    return any(any(c.startswith(p) for p in prefixes) for c in codes)


def _match_any(text: str, patterns: Iterable[str]) -> bool:
    t = fold(text)
    return any(re.search(p, t) for p in patterns)


def classify_procedure(name: str, cfg: dict) -> str | None:
    for pt in cfg["procedure_types"]:
        if _match_any(name, pt["patterns"]):
            return pt["key"]
    return None


_LABEL_LINE = re.compile(r"^\s*([A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ][A-Za-zÁČĎÉĚÍŇÓŘŠŤÚŮÝŽáčďéěíňóřšťúůýž. ]{0,25}):")


def history_blocks(text: str, labels: tuple[str, ...] = ("OA", "FA")) -> list[str]:
    """Personal (OA) and medication (FA) history blocks; family history (RA) is excluded.

    A block starts with ``OA:`` and continues over indented lines until the next ``Label:``.
    """
    out: list[str] = []
    current: list[str] | None = None
    for line in text.splitlines():
        m = _LABEL_LINE.match(line)
        if m:
            if current is not None:
                out.append("\n".join(current))
                current = None
            if m.group(1).strip().upper() in labels:
                current = [line[m.end():]]
        elif current is not None:
            if line.strip():
                current.append(line)
            else:
                out.append("\n".join(current))
                current = None
    if current is not None:
        out.append("\n".join(current))
    return out


def mentions(blocks: Iterable[str], patterns: Iterable[str], negation: Iterable[str]) -> bool:
    """True if a pattern occurs in a clause that is not negated ("bez radioterapie")."""
    pats = list(patterns)
    negs = [fold(n) for n in negation]
    for block in blocks:
        for clause in re.split(r"[,;\n]", fold(block)):
            for p in pats:
                m = re.search(p, clause)
                if m and not any(n in clause[: m.start()] for n in negs):
                    return True
    return False


_ROMAN = {"i": "1", "ii": "2", "iii": "3", "iv": "4"}
_TNM_RE = re.compile(r"\bstadi(?:um|a)?\s*:?\s*(iv|iii|ii|i|[1-4])[abc]?\b|\bst\.\s*(iv|iii|ii|i|[1-4])[abc]?\b")
# a day in text: relative "D+3" (anonymized dataset) or a date "15. 3. 2025" (demo dataset)
_DAY = r"(d[+-]?\d+|\d{1,2}\.\s*\d{1,2}\.\s*\d{4})"
_STAY_RE = re.compile(rf"hospitalizovan\w* od:\s*{_DAY}\s+do:\s*{_DAY}")
_EXITUS_RE = re.compile(rf"{_DAY}[^\n.]{{0,80}}exitus")


def day_of(token: str, op_date: date | None) -> int | None:
    """Day relative to the operation from "d+3" or "15. 3. 2025" (folded text)."""
    token = token.strip()
    if token.startswith("d"):
        return int(token[1:])
    m = re.match(r"(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})", token)
    if not m or op_date is None:
        return None
    try:
        return (date(int(m.group(3)), int(m.group(2)), int(m.group(1))) - op_date).days
    except ValueError:
        return None
_SEXAGE_RE = re.compile(r"\[(muz|zena),\s*(\d{1,3})\s*let\]")
# demo dataset header "Pacient:  NOVÁKOVÁ Jana, RČ 655312/1234, 58 let" (documentation/demo_dataset.md)
_RC_AGE_RE = re.compile(r"\brc (\d{2})(\d{2})(\d{2})/\d{3,4}, (\d{1,3}) let")


def tnm_stage(texts: Iterable[str], cancer: bool) -> str:
    if not cancer:
        return "missing"
    for t in texts:
        m = _TNM_RE.search(fold(t))
        if m:
            v = m.group(1) or m.group(2)
            return _ROMAN.get(v, v)
    return "unknown"


def _date(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).date() if "T" in s else date.fromisoformat(s[:10])
    except ValueError:
        return None


def max_grade(grades: Iterable[str | None]) -> str | None:
    gs = [g for g in grades if g in GRADE_ORDER]
    return max(gs, key=GRADE_ORDER.__getitem__) if gs else None


# ---------------------------------------------------------------- main builder


def operator_of(procedure: dict | None) -> str | None:
    """Operating surgeon: performer with function "operatér" (or the first performer)."""
    performers = (procedure or {}).get("performer") or []
    for p in performers:
        if fold((p.get("function") or {}).get("text", "")).startswith("operater"):
            return (p.get("actor") or {}).get("display")
    return (performers[0].get("actor") or {}).get("display") if performers else None


def department_of(case_id: str, encounter: dict, cfg: dict) -> str:
    sp = (encounter.get("serviceProvider") or {}).get("display")
    if sp:
        return sp
    dep = cfg.get("departments") or {}
    return (dep.get("assignments") or {}).get(case_id) or dep.get("default") or "Nemocnice"


def build_facts(
    case: CaseInput,
    patient: dict,
    encounter: dict,
    conditions: list[dict],
    procedures: list[dict],
    complications: list[ComplicationLite] | None,
    cfg: dict,
) -> CaseFacts | Exclusion:
    """Facts for one hospitalization, or an :class:`Exclusion` with the reason."""
    surg = [p for p in procedures if p["id"].startswith("proc-surg")] or [
        p for p in procedures if (p.get("code") or {}).get("text") and p.get("performedPeriod")
    ]
    surg.sort(key=lambda p: (p.get("performedPeriod") or {}).get("start") or p.get("performedDateTime") or "")
    primary = None
    ptype = None
    for p in surg:
        ptype = classify_procedure((p.get("code") or {}).get("text", ""), cfg)
        if ptype:
            primary = p
            break
    if primary is None and case.operation_name:
        ptype = classify_procedure(case.operation_name, cfg)
    if ptype is None:
        return Exclusion(case.case_id, "not_resection")
    pname = (primary.get("code") or {}).get("text", "") if primary else (case.operation_name or "")

    codes = _codes(conditions)
    all_codes = [c for c, _ in codes]
    if case.diagnosis_code:
        all_codes.append(case.diagnosis_code.replace(".", "").upper())
    icd = cfg["icd"]
    if _has_prefix(all_codes, icd["exclude"]):
        return Exclusion(case.case_id, "acute_pancreatitis")

    adm_day = case.admission.day if case.admission else None
    dis_day = case.discharge.day if case.discharge else None
    # The operation header holds only the first segment of the stay; transfers inside the
    # hospital (e.g. to ICU) continue it. The discharge summary states the whole stay.
    # operation date / year
    op_date = _date((primary or {}).get("performedPeriod", {}).get("start")) if primary else None
    if op_date is None:
        op_date = _date((encounter.get("period") or {}).get("start"))
    year = op_date.year if op_date else None
    pairs = [
        (day_of(a, op_date), day_of(b, op_date)) for d in case.documents if d.has_text
        for a, b in _STAY_RE.findall(fold(d.content))
    ]
    stay = [(a, b) for a, b in pairs if a is not None and b is not None and a <= 0 <= b]  # stay with the operation
    if stay:
        adm_day = min([a for a, _ in stay] + ([adm_day] if adm_day is not None else []))
        dis_day = max([b for _, b in stay] + ([dis_day] if dis_day is not None else []))
    hosp_codes = [c for c, d in codes if d is None or adm_day is None or d >= adm_day]
    main_dg = (case.diagnosis_code or "").replace(".", "").upper()


    # demographics: FHIR Patient first, then the header of the discharge summary "[žena, 58 let]"
    sources: dict[str, str] = {}
    gender = patient.get("gender")
    male = True if gender == "male" else False if gender == "female" else None
    birth = _date(patient.get("birthDate"))
    age = None
    if birth and op_date:
        age = op_date.year - birth.year - ((op_date.month, op_date.day) < (birth.month, birth.day))
        sources["age"] = "Patient.birthDate"
    if age is None or male is None:
        for d in case.documents:
            if not d.has_text:
                continue
            t = fold(d.content)
            m = _SEXAGE_RE.search(t)
            if m:
                sex_male, years = m.group(1) == "muz", int(m.group(2))
            elif (m := _RC_AGE_RE.search(t)):
                sex_male, years = int(m.group(2)) < 50, int(m.group(4))  # women: month + 50
            else:
                continue
            if male is None:
                male = sex_male
                sources["sex"] = "text"
            if age is None:
                age = years
                sources["age"] = "text"
            break

    los = float(dis_day - adm_day) if adm_day is not None and dis_day is not None else None

    # death: Patient.deceasedDateTime -> discharge summary "ZEMŘEL" / "exitus" -> Clavien–Dindo V
    death_day = None
    dec = _date(patient.get("deceasedDateTime")) if isinstance(patient.get("deceasedDateTime"), str) else None
    if dec and op_date:
        death_day = (dec - op_date).days
        sources["death"] = "Patient.deceasedDateTime"
    if death_day is None:
        for d in case.documents:
            if not d.has_text:
                continue
            t = fold(d.content)
            if "nemocny zemrel" in t or "exitus letalis" in t:
                m = _EXITUS_RE.search(t)
                day = day_of(m.group(1), op_date) if m else None
                death_day = day if day is not None else (dis_day if dis_day is not None else d.day)
                sources["death"] = "text"
                break
    certain = [c for c in complications or [] if c.certain and c.grade]
    if death_day is None:
        v = [c for c in certain if c.grade == "V"]
        if v:
            death_day = min(c.day for c in v)
            sources["death"] = "Clavien–Dindo V"
    followup_limit = int(cfg.get("followup_days", 90))
    death_90 = death_day is not None and death_day <= followup_limit
    death_hosp = death_day is not None and (dis_day is None or death_day <= dis_day)
    followup = case.window_end.day if case.window_end else dis_day

    # complications per portal definition (ICD-10 in the hospitalization, or a further operation)
    further_ops = [p for p in surg if p is not primary]
    surgical = _has_prefix(hosp_codes, icd["surgical_complications"]) or bool(further_ops)
    other = _has_prefix(hosp_codes, icd["other_complications"])

    # comorbidities: structured first (ICD / ATC before the operation), then OA/FA text
    pre_docs = [d for d in case.documents if d.has_text and (d.day is None or d.day <= 0)]
    blocks = [b for d in pre_docs for b in history_blocks(d.content)]
    txt = cfg["text"]
    neg = txt.get("negation", [])
    pre_atc = [m.atc.upper() for m in case.medications if m.atc and (m.rel_time is None or m.rel_time.day <= 0)]
    atc = cfg["atc"]

    def flag(name: str, structured: bool) -> bool:
        if structured:
            sources[name] = "structured"
            return True
        if name in txt and mentions(blocks, txt[name], neg):
            sources[name] = "text"
            return True
        return False

    diabetes = flag("diabetes", _has_prefix(all_codes, icd["diabetes"]) or _has_prefix(pre_atc, atc["diabetes"]))
    anticoag = flag("anticoagulants", _has_prefix(pre_atc, atc["anticoagulants"]))
    hypert = flag("hypertension", _has_prefix(pre_atc, atc["hypertension"]))
    chemo = flag("chemotherapy", _has_prefix(pre_atc, atc["chemotherapy"]))
    radio = flag("radiotherapy", False)

    dg_c = main_dg.startswith("C") or (not main_dg and _has_prefix(all_codes, icd["any_cancer"]))
    dg_c25 = main_dg.startswith("C25") if main_dg else _has_prefix(all_codes, icd["pancreas_cancer"])
    tnm = tnm_stage([d.content for d in case.documents if d.has_text], dg_c)

    analysed = complications is not None
    cdc = None
    if analysed:
        cdc = max_grade(c.grade for c in certain) or "0"
    pending = any(c.status == "ai_suspected" for c in complications or [])

    lap = _match_any(pname, cfg.get("laparoscopic_patterns", []))
    return CaseFacts(
        case_id=case.case_id, encounter_id=case.encounter_id.removeprefix("Encounter/"),
        patient_id=case.patient_id.removeprefix("Patient/"), department=department_of(case.case_id, encounter, cfg),
        operator=operator_of(primary),
        start=(encounter.get("period") or {}).get("start") or "", year=year, procedure_type=ptype, procedure_name=pname, laparoscopic=lap, age=age, male=male, los_days=los,
        death_90=death_90, death_hospital=death_hosp, death_day=death_day, followup_days=followup,
        surgical_complication=surgical, other_complication=other, dg_c25=dg_c25, dg_c=dg_c,
        chemotherapy=chemo, radiotherapy=radio, diabetes=diabetes, anticoagulants=anticoag, hypertension=hypert,
        tnm=tnm, cdc_grade=cdc, cdc_pending=pending, analysed=analysed, sources=sources,
    )


def first_hospitalizations(facts: list[CaseFacts]) -> tuple[list[CaseFacts], list[Exclusion]]:
    """Portal rule: only the first hospitalization with a resection per patient counts."""
    by_patient: dict[str, list[CaseFacts]] = {}
    for f in facts:
        by_patient.setdefault(f.patient_id, []).append(f)
    keep, excluded = [], []
    for items in by_patient.values():
        items.sort(key=lambda f: (f.start, f.case_id))
        keep.append(items[0])
        excluded += [Exclusion(f.case_id, "readmission") for f in items[1:]]
    return keep, excluded


def as_dict(f: Any) -> dict:
    return {k: getattr(f, k) for k in f.__slots__}  # type: ignore[attr-defined]
