"""Neutral case model consumed by the harness, and adapters that build it.

The harness never reads XML directly. Input is a FHIR Bundle produced by the
XML -> FHIR parser (``src/xml_parser``, maintained by a colleague) or read from the
FHIR server. ``case_from_bundle`` collects every text-bearing resource and keeps the
original text untouched – citation offsets are computed on exactly this string.
"""

from __future__ import annotations

import base64
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from .timeutil import RelTime, parse_rel

EXT_BASE = "https://mezi-radky.duckdns.org/fhir/StructureDefinition/"
EXT_REL = EXT_BASE + "source-relative-datetime"
EXT_META = EXT_BASE + "source-metadata"
PSEUDONYM_SYSTEM = "https://mezi-radky.duckdns.org/fhir/sid/pseudonym"
# Canonical base until 2026-11-28 (DECISIONS). Data already loaded into IRIS (and on servers)
# still carries it, so reading accepts both: canonical_url() maps the old base to the new one.
CANONICAL_BASE = "https://mezi-radky.duckdns.org/fhir"
LEGACY_BASES = ("https://mezi-radky.cz/fhir",)


def canonical_url(url: str | None) -> str:
    """Identifier system / extension URL with a legacy base rewritten to the current one."""
    url = url or ""
    for base in LEGACY_BASES:
        if url.startswith(base):
            return CANONICAL_BASE + url[len(base):]
    return url


def identifier_value(resource: dict, system: str) -> str | None:
    """Value of the identifier with ``system`` (old or new canonical base)."""
    return next((i.get("value") for i in resource.get("identifier", []) if canonical_url(i.get("system")) == system), None)


@dataclass(slots=True)
class CaseDocument:
    id: str  # FHIR reference, e.g. "DocumentReference/doc-..."
    doc_type: str  # TypDokumentu, e.g. "INP.Epikriza"
    order: int  # order in the source bundle (= order in XML)
    rel_time: RelTime | None
    content: str  # exact original text ("" when the document has no text)
    note: str | None = None  # retrieval note for documents without text
    period_start: RelTime | None = None
    metadata: list[tuple[str, str]] = field(default_factory=list)  # source Metadata Items (Key -> value, source order)

    @property
    def has_text(self) -> bool:
        return bool(self.content.strip())

    @property
    def day(self) -> int | None:
        return self.rel_time.day if self.rel_time else None


@dataclass(slots=True)
class MedicationOrder:
    """Structured medication (``RCP.Lek`` -> MedicationRequest)."""

    id: str
    name: str
    atc: str | None
    dosage: str | None
    rel_time: RelTime | None
    # original ``Metadata/Item`` values of the RCP.Lek record, in source order: [(Key, value), ...]
    source_items: list[tuple[str, str]] = field(default_factory=list)

    def record_text(self) -> str:
        """The eRecept record as it is in the source XML, one ``Key: value`` line per item."""
        return "\n".join(f"{k}: {v}" for k, v in self.source_items)

    def name_span(self) -> tuple[int, int] | None:
        """Position of the ``LekNazev`` line in :meth:`record_text` (what a click highlights)."""
        pos = 0
        for k, v in self.source_items:
            line = f"{k}: {v}"
            if k == "LekNazev":
                return pos, pos + len(line)
            pos += len(line) + 1
        return None


@dataclass(slots=True)
class CaseInput:
    case_id: str
    patient_id: str
    encounter_id: str
    procedure_id: str | None
    operation_name: str | None
    diagnosis_code: str | None
    diagnosis_text: str | None
    op_start: RelTime | None
    op_end: RelTime | None
    admission: RelTime | None
    discharge: RelTime | None
    window_start: RelTime | None
    window_end: RelTime | None
    documents: list[CaseDocument] = field(default_factory=list)
    medications: list[MedicationOrder] = field(default_factory=list)

    def document(self, ref: str) -> CaseDocument | None:
        for doc in self.documents:
            if doc.id == ref:
                return doc
        return None


# ---------------------------------------------------------------- FHIR helpers


def _ext(resource: dict, url: str) -> list[dict]:
    return [e for e in resource.get("extension", []) if canonical_url(e.get("url")) == url]


def _sub(ext: dict, url: str) -> Any:
    for e in ext.get("extension", []):
        if e.get("url") == url:
            for key, value in e.items():
                if key.startswith("value"):
                    return value
            return e
    return None


def _rel_values(resource: dict) -> dict[str, str]:
    out: dict[str, str] = {}
    for ext in _ext(resource, EXT_REL):
        for e in ext.get("extension", []):
            if "valueString" in e:
                out.setdefault(e["url"], e["valueString"])
    return out


def _source_note(resource: dict) -> str | None:
    for ext in _ext(resource, EXT_META):
        for e in ext.get("extension", []):
            if e.get("url") == "note":
                return e.get("valueString")
    return None


def _source_attributes(resource: dict) -> dict[str, str]:
    for ext in _ext(resource, EXT_META):
        for e in ext.get("extension", []):
            if e.get("url") == "attributes":
                return {x["url"]: x.get("valueString", "") for x in e.get("extension", [])}
    return {}


def _source_items(resource: dict) -> list[tuple[str, str]]:
    """``Metadata/Item`` of the source document (lossless parser extension), in source order."""
    items: list[tuple[int, str, str]] = []
    for ext in _ext(resource, EXT_META):
        for e in ext.get("extension", []):
            if e.get("url") != "item":
                continue
            f = {x["url"]: x.get("valueString", x.get("valueInteger")) for x in e.get("extension", []) if x["url"] != "attributes"}
            items.append((int(f.get("index") or 0), str(f.get("key") or ""), str(f.get("value") or "")))
    return [(k, v) for _, k, v in sorted(items)]


def _decode(attachment: dict | None) -> str:
    if not attachment or "data" not in attachment:
        return ""
    return base64.b64decode(attachment["data"]).decode("utf-8")


def _doc_time(rel: dict[str, str]) -> RelTime | None:
    return parse_rel(rel.get("DateTimeofDocument")) or parse_rel(rel.get("DateStart"))


def _operation_attrs(encounter: dict) -> tuple[dict[str, str], dict[str, str]]:
    op: dict[str, str] = {}
    redcap: dict[str, str] = {}
    for ext in _ext(encounter, EXT_META):
        for e in ext.get("extension", []):
            target = op if e.get("url") == "operation" else redcap if e.get("url") == "redcap" else None
            if target is None:
                continue
            for x in e.get("extension", []):
                if "valueString" in x:
                    target[x["url"]] = x["valueString"]
    return op, redcap


# ---------------------------------------------------------------- end of the whole hospitalization

_DAY_TOKEN = r"(d[+-]?\d+|\d{1,2}\.\s*\d{1,2}\.\s*\d{4})"
_STAY_RE = re.compile(rf"hospitalizovan\w* od:\s*{_DAY_TOKEN}\s+do:\s*{_DAY_TOKEN}")


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def _token_day(token: str, op_date: date | None) -> int | None:
    """Day relative to the operation from "d+3" (anonymized texts) or "15. 3. 2025" (demo texts)."""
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


def _iso_date(value: str | None) -> date | None:
    try:
        return date.fromisoformat(value[:10]) if value else None
    except ValueError:
        return None


def hospital_discharge(
    header: RelTime | None, segment_ends: list[RelTime], texts: list[str], op_date: date | None
) -> RelTime | None:
    """End of the whole hospitalization, not of the operating ward's segment.

    The operation header (``DTPropusteni``) closes only the first segment of the stay – a
    transfer to ICU/another ward starts a new one, and 61 of 500 cases have it earlier than
    the real discharge (often D+0). Order: the discharge summary's "hospitalizován od … do …"
    (the stay that contains the operation), then the latest segment end, then the header.
    """
    by_text = [
        b for t in texts for a, b in (
            (_token_day(x, op_date), _token_day(y, op_date)) for x, y in _STAY_RE.findall(_fold(t))
        ) if a is not None and b is not None and a <= 0 <= b
    ]
    candidates = [r for r in segment_ends if r is not None]
    if by_text:
        day = max(by_text)
        same_day = [r for r in candidates + ([header] if header else []) if r.day == day]
        best = max(same_day, key=lambda r: r.minutes or 0) if same_day else RelTime(day=day, minutes=None)
    elif candidates:
        best = max(candidates, key=lambda r: (r.day, r.minutes or 0))
    else:
        return header
    if header is not None and best.day < header.day:
        return header
    return best


def case_from_bundle(bundle: dict) -> CaseInput:
    """Build a :class:`CaseInput` from a FHIR Bundle of one case (patient + operation)."""
    resources = [e["resource"] for e in bundle.get("entry", [])]
    patient = next(r for r in resources if r["resourceType"] == "Patient")
    encounter = next(r for r in resources if r["resourceType"] == "Encounter")
    # case id: pseudonym on the Encounter (demo seed links several cases to one patient),
    # otherwise the pseudonym on the Patient (parser output)
    case_id = (
        identifier_value(encounter, PSEUDONYM_SYSTEM)
        or identifier_value(patient, PSEUDONYM_SYSTEM)
        or patient["id"].upper()
    )
    op, redcap = _operation_attrs(encounter)

    documents: list[CaseDocument] = []
    medications: list[MedicationOrder] = []
    procedure_id = None
    operation_name = None
    for order, r in enumerate(resources):
        rt = r["resourceType"]
        ref = f"{rt}/{r['id']}"
        rel = _rel_values(r)
        if rt == "DocumentReference":
            documents.append(
                CaseDocument(
                    id=ref,
                    doc_type=(r.get("type") or {}).get("text", ""),
                    order=order,
                    rel_time=_doc_time(rel),
                    content=_decode((r.get("content") or [{}])[0].get("attachment")),
                    note=_source_note(r),
                    period_start=parse_rel(rel.get("DateStart")),
                    metadata=_source_items(r),
                )
            )
        elif rt == "DiagnosticReport":
            form = (r.get("presentedForm") or [None])[0]
            documents.append(
                CaseDocument(
                    id=ref,
                    doc_type=(r.get("code") or {}).get("text", ""),
                    order=order,
                    rel_time=_doc_time(rel),
                    content=_decode(form),
                    note=_source_note(r),
                    period_start=parse_rel(rel.get("DateStart")),
                    metadata=_source_items(r),
                )
            )
        elif rt == "AllergyIntolerance":
            attrs = _source_attributes(r)
            documents.append(
                CaseDocument(
                    id=ref,
                    doc_type=attrs.get("TypDokumentu", "PAC.Alergie"),
                    order=order,
                    rel_time=_doc_time(rel),
                    content=(r.get("code") or {}).get("text", ""),
                    note=_source_note(r),
                )
            )
        elif rt == "MedicationRequest":
            med = r.get("medicationCodeableConcept") or {}
            atc = next((c.get("code") for c in med.get("coding", []) if "atc" in c.get("system", "")), None)
            dosage = (r.get("dosageInstruction") or [{}])[0].get("text")
            medications.append(
                MedicationOrder(id=ref, name=med.get("text", ""), atc=atc, dosage=dosage, rel_time=_doc_time(rel),
                                source_items=_source_items(r))
            )
        elif rt == "Procedure" and r["id"].startswith("proc-surg") and procedure_id is None:
            procedure_id = ref
            operation_name = (r.get("code") or {}).get("text")

    # segments of the stay (INP.HospZprava metadata: DTPrijeti/DTPropusteni per ward)
    segment_ends = [
        rt for r in resources if r["resourceType"] == "DocumentReference"
        for k, v in _source_items(r) if k == "DTPropusteni" and (rt := parse_rel(v)) is not None
    ]
    # calendar date of D+0 (demo texts carry real dates): the operation's start, else derived
    # from the encounter start and the admission day
    surgery = next((r for r in resources if r["resourceType"] == "Procedure" and r["id"].startswith("proc-surg")), {})
    op_date = _iso_date((surgery.get("performedPeriod") or {}).get("start") or surgery.get("performedDateTime"))
    admission = parse_rel(op.get("DTPrijeti"))
    if op_date is None and admission is not None:
        start = _iso_date((encounter.get("period") or {}).get("start"))
        op_date = start - timedelta(days=admission.day) if start else None

    diagnosis_code = redcap.get("dg")
    diagnosis_text = None
    for r in resources:
        if r["resourceType"] == "Condition":
            codes = [c.get("code") for c in (r.get("code") or {}).get("coding", [])]
            if diagnosis_code and diagnosis_code in codes and (r.get("code") or {}).get("text"):
                diagnosis_text = r["code"]["text"]
                break

    return CaseInput(
        case_id=case_id,
        patient_id=f"Patient/{patient['id']}",
        encounter_id=f"Encounter/{encounter['id']}",
        procedure_id=procedure_id,
        operation_name=operation_name,
        diagnosis_code=diagnosis_code,
        diagnosis_text=diagnosis_text,
        op_start=parse_rel(op.get("op_start")),
        op_end=parse_rel(op.get("op_end")),
        admission=parse_rel(op.get("DTPrijeti")),
        discharge=hospital_discharge(
            parse_rel(op.get("DTPropusteni")),
            segment_ends,
            [d.content for d in documents if d.content],
            op_date,
        ),
        window_start=parse_rel(op.get("window_start")),
        window_end=parse_rel(op.get("window_end")),
        documents=documents,
        medications=medications,
    )


# ------------------------------------------------------------ parser interface


def parse_xml(path: str | Path) -> dict:
    """Interface to the colleague's XML -> FHIR parser (``src/xml_parser``).

    Returns a transaction Bundle for one case. The spec files are read-only here
    (``update=False``), so a run never modifies the parser's spec.
    """
    from datetime import date  # noqa: F401  (kept for parity with parser API)

    from xml_parser.build import make_bundle
    from xml_parser.ingest import parse_patient_file
    from xml_parser.mapping import Mapper
    from xml_parser.spec import SpecManager
    from xml_parser.timeanchor import get_timezone, parse_anchor

    issues: list = []
    patient = parse_patient_file(Path(path), issues)
    if patient is None:
        raise ValueError(f"cannot parse {path}: {[i.message for i in issues]}")
    spec = SpecManager(update=False)
    mapper = Mapper(
        spec=spec,
        anchor=parse_anchor(spec.anchor),
        tz=get_timezone(spec.timezone),
        base_url=spec.base_url,
        version=spec.version,
    )
    resources = mapper.build_patient(patient)
    return make_bundle(patient, resources, spec.base_url, spec=spec)


def case_from_xml(path: str | Path) -> CaseInput:
    return case_from_bundle(parse_xml(path))
