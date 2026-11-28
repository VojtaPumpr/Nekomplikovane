"""Explicitní mapování kanonického XML modelu na FHIR R4.

Pravidla:
- žádný fallback mezi různými zdrojovými poli,
- žádné výchozí klinické texty ani dopočty,
- každý zdrojový atribut a Item zůstává v ``source-metadata`` extension,
- kódy se doplňují jen explicitními pravidly (MKN-10, ATC).
"""

from __future__ import annotations

import base64
import html
import re
import uuid
from datetime import date, datetime
from typing import Any, Iterable

from . import timeanchor
from .model import Issue, RawDocument, RawItem, RawPatient
from .spec import SpecManager

# Czech national code systems from the HL7 Czech Terminology IG
# (https://hl7.cz/terminology/). MKN-10 is the Czech ICD-10 variant; ATC CZ
# (dlp-atc) is the Czech national version of the WHO ATC classification.
MKN10_SYS = "https://uzis.cz/terminology/CodeSystem/mkn-10"
ATC_CZ_SYS = "https://sukl.cz/terminology/CodeSystem/dlp-atc"
ICD10_SYS = "http://hl7.org/fhir/sid/icd-10"
LOINC_SYS = "http://loinc.org"
UCUM_SYS = "http://unitsofmeasure.org"
OBSERVATION_CATEGORY_SYS = "http://terminology.hl7.org/CodeSystem/observation-category"
VITALSIGNS_PROFILE = "http://hl7.org/fhir/StructureDefinition/vitalsigns"
DATA_ABSENT_REASON = "http://hl7.org/fhir/StructureDefinition/data-absent-reason"
EU_PROFILES = {
    "Patient": "http://hl7.eu/fhir/base/StructureDefinition/patient-eu-core",
    "Condition": "http://hl7.eu/fhir/base/StructureDefinition/condition-eu-core",
    "Procedure": "http://hl7.eu/fhir/base/StructureDefinition/procedure-eu-core",
    "MedicationRequest": (
        "http://hl7.eu/fhir/base/StructureDefinition/medicationRequest-eu-core"
    ),
    "AllergyIntolerance": (
        "http://hl7.eu/fhir/base/StructureDefinition/allergyIntolerance-eu-core"
    ),
}
# Czech source key -> (LOINC code, UCUM unit, UCUM code)
VITAL_DEFINITIONS = {
    "Vyska": ("8302-2", "cm", "cm"),
    "Vaha": ("29463-7", "kg", "kg"),
    "Teplota": ("8310-5", "°C", "Cel"),
    "Tep": ("8867-4", "/min", "/min"),
    "Systolicky": ("8480-6", "mm[Hg]", "mm[Hg]"),
    "Diastolicky": ("8462-4", "mm[Hg]", "mm[Hg]"),
    "Dechu": ("9279-1", "/min", "/min"),
}
BP_LOINC = "85354-9"
DG_KEYS = ("DG", "DGH", "DGZakladni", "DGPrijeti", "DGOperace", "DGOperacni")
VITAL_KEYS = ("Vyska", "Vaha", "Teplota", "Tep", "Systolicky", "Diastolicky", "Dechu")
DOCUMENT_REFERENCE_TYPES = {
    "INP.Epikriza",
    "AMB.Karta",
    "AMB.Zaznam",
    "PAC.Anamneza",
    "INP.HospZprava",
    "INP.PrijmaciZprava",
    "OPE.Protokol",
    "INP.ZaverecnaZprava",
    "RCP.Hlavicka",
}
MKN10_RE = re.compile(r"^[A-Z]\d{2,4}$")


def ref(resource_type: str, resource_id: str) -> dict[str, str]:
    return {"reference": f"{resource_type}/{resource_id}"}


def _is_placeholder(value: str) -> bool:
    text = value.strip()
    return len(text) >= 2 and text.startswith("[") and text.endswith("]")


def _parse_decimal(value: str | None) -> float | None:
    if value is None:
        return None
    text = value.strip().replace("\u00a0", "").replace(" ", "")
    if not text:
        return None
    try:
        return float(text.replace(",", "."))
    except ValueError:
        return None


def _normalize_mkn10(value: str | None) -> str | None:
    if value is None or not value.strip() or _is_placeholder(value):
        return None
    token = value.strip().split()[0].upper().replace(".", "")
    return token if MKN10_RE.match(token) else None


class Mapper:
    def __init__(
        self,
        spec: SpecManager,
        anchor: date,
        tz,
        base_url: str,
        version: str,
    ) -> None:
        self.spec = spec
        self.anchor = anchor
        self.tz = tz
        self.base_url = base_url.rstrip("/")
        self.version = version
        self.patient: RawPatient | None = None
        self.issues: list[Issue] = []
        self._issue_seen: set[tuple] = set()
        self._resources: list[dict] = []
        self._resource_keys: set[tuple[str, str]] = set()

    # ------------------------------------------------------------------
    # veřejné API
    # ------------------------------------------------------------------
    def build_patient(self, patient: RawPatient) -> list[dict]:
        self.patient = patient
        self.issues = []
        self._issue_seen = set()
        self._resources = []
        self._resource_keys = set()

        self._add(self._patient_resource())
        self._add(self._encounter_resource())

        for doc in patient.operation.documents:
            typ = doc.typ
            if not typ:
                continue
            if not self.spec.is_known_type(typ):
                continue
            document_resources = self._map_document(doc)
            for resource in document_resources:
                self._add(resource)
            if document_resources:
                self._add_dg_conditions(doc)

        redcap_dg = patient.operation.redcap_attrs.get("dg", "")
        if redcap_dg.strip():
            self._add(self._redcap_condition(redcap_dg))

        for resource in self._resources:
            self._add_narrative(resource)
        return list(self._resources)

    # ------------------------------------------------------------------
    # infrastruktura
    # ------------------------------------------------------------------
    def _add(self, resource: dict | None) -> None:
        if resource is None:
            return
        key = (resource["resourceType"], resource["id"])
        if key in self._resource_keys:
            self._warn(
                "duplicate-resource",
                f"Duplicitní resource {key[0]}/{key[1]}; první výskyt ponechán",
            )
            return
        self._resource_keys.add(key)
        self._resources.append(resource)

    _NARRATIVE_PREFIXES = {
        "Condition": "Diagnóza",
        "Procedure": "Procedura",
        "Observation": "Pozorování",
        "AllergyIntolerance": "Alergie",
        "ServiceRequest": "Žádanka",
        "DiagnosticReport": "Nález",
    }

    def _add_narrative(self, resource: dict) -> None:
        if "text" in resource:
            return
        summary = self._narrative_summary(resource)
        resource["text"] = {
            "status": "generated",
            "div": (
                '<div xmlns="http://www.w3.org/1999/xhtml" '
                'xml:lang="cs" lang="cs"><p>'
                f"{html.escape(summary)}</p></div>"
            ),
        }

    def _narrative_summary(self, resource: dict) -> str:
        resource_type = resource["resourceType"]
        pseudonym = self.patient.pseudonym if self.patient else resource.get("id", "")
        if resource_type == "Patient":
            return f"Pacient {pseudonym}"
        if resource_type == "Encounter":
            period = resource.get("period") or {}
            if period.get("start") and period.get("end"):
                return (
                    f"Hospitalizace {pseudonym}: "
                    f"{period['start']} – {period['end']}"
                )
            return f"Hospitalizace {pseudonym}"
        if resource_type == "DocumentReference":
            text = (resource.get("type") or {}).get("text")
            if text:
                return f"Dokument: {text}"
        if resource_type == "MedicationRequest":
            text = (resource.get("medicationCodeableConcept") or {}).get("text")
            if text:
                return f"Lék: {text}"
        code = resource.get("code")
        if isinstance(code, dict):
            text = code.get("text")
            if not text and code.get("coding"):
                text = code["coding"][0].get("code")
            prefix = self._NARRATIVE_PREFIXES.get(resource_type)
            if text and prefix:
                return f"{prefix}: {text}"
        return f"{resource_type}/{resource.get('id', '')}"

    def _warn(
        self,
        code: str,
        message: str,
        doc: RawDocument | None = None,
        key: str | None = None,
    ) -> None:
        file_name = self.patient.source_file.name if self.patient else None
        signature = (code, file_name, doc.index if doc else None, key, message)
        if signature in self._issue_seen:
            return
        self._issue_seen.add(signature)
        self.issues.append(
            Issue(
                "warning",
                code,
                message,
                file=file_name,
                document=doc.index if doc else None,
                key=key,
            )
        )

    def _error(
        self,
        code: str,
        message: str,
        doc: RawDocument | None = None,
        key: str | None = None,
    ) -> None:
        file_name = self.patient.source_file.name if self.patient else None
        signature = (code, file_name, doc.index if doc else None, key, message)
        if signature in self._issue_seen:
            return
        self._issue_seen.add(signature)
        self.issues.append(
            Issue(
                "error",
                code,
                message,
                file=file_name,
                document=doc.index if doc else None,
                key=key,
            )
        )

    def _rid(self, prefix: str, *parts: object) -> str:
        pseudonym = self.patient.pseudonym if self.patient else "unknown"
        raw = "|".join([pseudonym] + [str(part) for part in parts])
        value = uuid.uuid5(uuid.NAMESPACE_URL, "mezi-radky|" + raw)
        return f"{prefix}-{value}"

    def _base(self, resource_type: str, resource_id: str) -> dict:
        return {"resourceType": resource_type, "id": resource_id, "language": "cs"}

    def _apply_profile(self, resource: dict, url: str) -> None:
        meta = resource.setdefault("meta", {})
        profiles = meta.setdefault("profile", [])
        if url not in profiles:
            profiles.append(url)

    def _defaults(self, resource_type: str) -> dict:
        return self.spec.structural_defaults(resource_type)

    def _date(
        self,
        raw: str | None,
        doc: RawDocument | None = None,
        field: str | None = None,
    ) -> str | None:
        if raw is None or not str(raw).strip():
            return None
        try:
            return timeanchor.to_fhir_datetime(raw, anchor=self.anchor, tz=self.tz)
        except ValueError as exc:
            self._warn(
                "invalid-datetime",
                f"Hodnotu {raw!r} nelze převést na dateTime: {exc}",
                doc=doc,
                key=field or raw,
            )
            return None

    def _period(
        self,
        start_raw: str | None,
        end_raw: str | None,
        doc: RawDocument | None = None,
        field: str = "period",
    ) -> dict | None:
        start = self._date(start_raw, doc=doc, field=f"{field}.start")
        end = self._date(end_raw, doc=doc, field=f"{field}.end")
        if start and end:
            try:
                if datetime.fromisoformat(end) < datetime.fromisoformat(start):
                    self._warn(
                        "period-inverted",
                        f"{field}: konec {end_raw!r} je před začátkem {start_raw!r}; "
                        "Period se do FHIR nedá, raw hodnoty zůstávají v metadata extension",
                        doc=doc,
                        key=field,
                    )
                    return None
            except ValueError:
                pass
        result: dict[str, str] = {}
        if start:
            result["start"] = start
        if end:
            result["end"] = end
        return result or None

    # ------------------------------------------------------------------
    # extension helpers
    # ------------------------------------------------------------------
    def _attrs_extensions(self, attrs: dict[str, str]) -> list[dict]:
        out: list[dict] = []
        for key, value in attrs.items():
            if value == "":
                out.append(
                    {
                        "url": key,
                        "extension": [{"url": "empty", "valueBoolean": True}],
                    }
                )
            else:
                out.append({"url": key, "valueString": value})
        return out

    def _item_extension(self, item: RawItem) -> dict:
        nested: list[dict] = [
            {"url": "key", "valueString": item.key},
            {"url": "index", "valueInteger": item.index},
        ]
        if item.value == "":
            nested.append({"url": "empty", "valueBoolean": True})
        else:
            nested.append({"url": "value", "valueString": item.value})
        if item.attrs:
            nested.append(
                {"url": "attributes", "extension": self._attrs_extensions(item.attrs)}
            )
        for name, values in item.children.items():
            for value in values:
                nested.append(
                    {
                        "url": "unknown-element",
                        "extension": [
                            {"url": "name", "valueString": name},
                            {"url": "value", "valueString": value},
                        ],
                    }
                )
        return {"url": "item", "extension": nested}

    def _raw_document_extension(self, doc: RawDocument) -> dict:
        nested: list[dict] = [
            {"url": "attributes", "extension": self._attrs_extensions(doc.attrs)}
        ]
        for item in doc.items:
            nested.append(self._item_extension(item))
        for note in doc.notes:
            if note == "":
                nested.append(
                    {"url": "note", "extension": [{"url": "empty", "valueBoolean": True}]}
                )
            else:
                nested.append({"url": "note", "valueString": note})
        # První Content je uložený v naturelním FHIR poli. Případné další
        # Content elementy se zachovají tady, aby se nic neztratilo.
        for extra_content in doc.contents[1:]:
            if extra_content == "":
                nested.append(
                    {
                        "url": "extra-content",
                        "extension": [{"url": "empty", "valueBoolean": True}],
                    }
                )
            else:
                nested.append({"url": "extra-content", "valueString": extra_content})
        for name, values in doc.children.items():
            for value in values:
                nested.append(
                    {
                        "url": "unknown-element",
                        "extension": [
                            {"url": "name", "valueString": name},
                            {"url": "value", "valueString": value},
                        ],
                    }
                )
        return {
            "url": f"{self.base_url}/StructureDefinition/source-metadata",
            "extension": nested,
        }

    def _raw_root_extension(self) -> dict:
        assert self.patient is not None
        nested: list[dict] = [
            {"url": "root", "extension": self._attrs_extensions(self.patient.root_attrs)}
        ]
        for name, values in self.patient.children.items():
            for value in values:
                nested.append(
                    {
                        "url": "unknown-element",
                        "extension": [
                            {"url": "name", "valueString": name},
                            {"url": "value", "valueString": value},
                        ],
                    }
                )
        return {
            "url": f"{self.base_url}/StructureDefinition/source-metadata",
            "extension": nested,
        }

    def _raw_operation_extension(self) -> dict:
        assert self.patient is not None
        operation = self.patient.operation
        nested: list[dict] = [
            {"url": "operation", "extension": self._attrs_extensions(operation.attrs)},
            {"url": "redcap", "extension": self._attrs_extensions(operation.redcap_attrs)},
        ]
        for name, values in operation.children.items():
            for value in values:
                nested.append(
                    {
                        "url": "unknown-element",
                        "extension": [
                            {"url": "name", "valueString": name},
                            {"url": "value", "valueString": value},
                        ],
                    }
                )
        return {
            "url": f"{self.base_url}/StructureDefinition/source-metadata",
            "extension": nested,
        }

    def _source_file_extension(self) -> dict:
        assert self.patient is not None
        return {
            "url": f"{self.base_url}/StructureDefinition/source-file",
            "valueString": self.patient.source_file.name,
        }

    def _source_field_extension(self, field: str, value: str) -> dict:
        return {
            "url": f"{self.base_url}/StructureDefinition/source-field",
            "extension": [
                {"url": "field", "valueString": field},
                {"url": "value", "valueString": value},
            ],
        }

    def _relative_datetime_extension(
        self,
        doc: RawDocument | None = None,
        start: str | None = None,
        end: str | None = None,
        operation: bool = False,
    ) -> dict | None:
        nested: list[dict] = []
        if start is not None and str(start).strip():
            nested.append({"url": "start", "valueString": start})
        if end is not None and str(end).strip():
            nested.append({"url": "end", "valueString": end})
        if doc is not None:
            for key in ("DateStart", "DateEnd"):
                value = doc.attrs.get(key)
                if value:
                    nested.append({"url": key, "valueString": value})
            for item in doc.items_with_key("DateTimeofDocument"):
                if item.value != "":
                    nested.append(
                        {"url": "DateTimeofDocument", "valueString": item.value}
                    )
        if operation and self.patient is not None:
            for key in (
                "op_start",
                "op_end",
                "window_start",
                "window_end",
                "DTPrijeti",
                "DTPropusteni",
            ):
                value = self.patient.operation.attrs.get(key)
                if value:
                    nested.append({"url": key, "valueString": value})
        if not nested:
            return None
        return {
            "url": f"{self.base_url}/StructureDefinition/source-relative-datetime",
            "extension": nested,
        }

    def _append_optional(self, extensions: list[dict], value: dict | None) -> None:
        if value is not None:
            extensions.append(value)

    # ------------------------------------------------------------------
    # společné resource
    # ------------------------------------------------------------------
    def _patient_ref(self) -> dict:
        assert self.patient is not None
        return ref("Patient", self.patient.slug)

    def _encounter_ref(self) -> dict:
        assert self.patient is not None
        return ref("Encounter", f"enc-{self.patient.slug}")

    def _patient_resource(self) -> dict:
        assert self.patient is not None
        resource = self._base("Patient", self.patient.slug)
        resource["identifier"] = [
            {
                "system": f"{self.base_url}/sid/pseudonym",
                "value": self.patient.pseudonym,
            }
        ]
        # The dataset is pseudonymised: required EU core demographics are
        # explicitly marked as unknown (HL7 Europe "Handling Missing Data").
        resource["name"] = [
            {
                "extension": [
                    {
                        "url": DATA_ABSENT_REASON,
                        "valueCode": "unknown",
                    }
                ]
            }
        ]
        resource["_birthDate"] = {
            "extension": [
                {
                    "url": DATA_ABSENT_REASON,
                    "valueCode": "unknown",
                }
            ]
        }
        self._apply_profile(resource, EU_PROFILES["Patient"])
        resource["extension"] = [
            self._raw_root_extension(),
            self._source_file_extension(),
        ]
        return resource

    def _encounter_resource(self) -> dict:
        assert self.patient is not None
        operation = self.patient.operation
        defaults = self._defaults("Encounter")
        resource = self._base("Encounter", f"enc-{self.patient.slug}")
        resource.update(
            {
                "status": defaults["status"],
                "class": defaults["class"],
                "subject": self._patient_ref(),
            }
        )
        resource["identifier"] = [
            {
                "system": f"{self.base_url}/sid/pseudonym",
                "value": self.patient.pseudonym,
            }
        ]
        period = self._period(
            operation.attrs.get("DTPrijeti"),
            operation.attrs.get("DTPropusteni"),
            field="Encounter.period",
        )
        if period:
            resource["period"] = period
        extensions = [
            self._raw_operation_extension(),
            self._source_file_extension(),
        ]
        self._append_optional(
            extensions,
            self._relative_datetime_extension(operation=True),
        )
        resource["extension"] = extensions
        return resource

    # ------------------------------------------------------------------
    # helpers pro mapování
    # ------------------------------------------------------------------
    def _local_type(self, doc: RawDocument) -> dict:
        return {
            "coding": [
                {
                    "system": f"{self.base_url}/CodeSystem/typ-dokumentu",
                    "code": doc.typ,
                }
            ],
            "text": doc.typ,
        }

    def _identifiers(self, doc: RawDocument, keys: Iterable[tuple[str, str]]) -> list[dict]:
        out: list[dict] = []
        for item_key, system_suffix in keys:
            for value in doc.item_values(item_key):
                if value.strip() and not _is_placeholder(value):
                    out.append(
                        {
                            "system": f"{self.base_url}/sid/{system_suffix}",
                            "value": value,
                        }
                    )
        return out

    def _attachment(self, doc: RawDocument) -> dict:
        attachment: dict[str, Any] = {}
        # IRIS odmítá zcela prázdný Attachment. Title je zdrojový
        # TypDokumentu, takže i metadata-only dokument má validní objekt
        # bez vymyšleného MIME typu nebo dat.
        if doc.typ:
            attachment["title"] = doc.typ
        mime = doc.mime_type
        if mime is not None and mime != "":
            attachment["contentType"] = mime
        if doc.content != "":
            attachment["data"] = base64.b64encode(doc.content.encode("utf-8")).decode(
                "ascii"
            )
        creation = self._date(
            doc.first_value("DateTimeofDocument"),
            doc=doc,
            field="DateTimeofDocument",
        )
        if creation:
            attachment["creation"] = creation
        return attachment

    def _mkn10_codeable(self, raw: str, display: str | None) -> dict:
        code = _normalize_mkn10(raw)
        text = display if display is not None and display.strip() else raw
        if code:
            codings = [{"system": MKN10_SYS, "code": code}]
            icd10 = self.spec.icd10_for(code)
            if icd10:
                coding = {"system": ICD10_SYS, "code": str(icd10.get("code", ""))}
                if icd10.get("display"):
                    coding["display"] = str(icd10["display"])
                codings.append(coding)
            return {"coding": codings, "text": text}
        return {"text": text}

    def _reason_codes(self, doc: RawDocument, keys: Iterable[str]) -> list[dict]:
        out: list[dict] = []
        for key in keys:
            for value in doc.item_values(key):
                if value.strip():
                    out.append(self._mkn10_codeable(value, None))
        return out

    # ------------------------------------------------------------------
    # dokumenty
    # ------------------------------------------------------------------
    def _map_document(self, doc: RawDocument) -> list[dict]:
        if doc.typ in DOCUMENT_REFERENCE_TYPES:
            resources: list[dict] = [self._document_reference(doc)]
        elif doc.typ == "RCP.Lek":
            resource = self._medication_request(doc)
            resources = [resource] if resource else []
        elif doc.typ in {"RIS.Zadanka", "LAB.Zadanka"}:
            resources = [self._service_request(doc)]
        elif doc.typ == "RIS.Vysetreni":
            resources = [self._ris_procedure(doc)]
        elif doc.typ in {"RIS.Nalez", "LAB.Metoda"}:
            resources = [self._diagnostic_report(doc)]
        elif doc.typ == "PAC.Alergie":
            resources = [self._allergy_intolerance(doc)]
        else:
            resources = []

        if doc.typ == "OPE.Protokol" and resources:
            resources.append(self._surgery_procedure(doc))
        if doc.typ == "INP.PrijmaciZprava" and resources:
            resources.extend(self._vital_observations(doc))
        return resources

    def _document_reference(self, doc: RawDocument) -> dict:
        defaults = self._defaults("DocumentReference")
        resource = self._base(
            "DocumentReference",
            self._rid(
                "doc",
                doc.index,
                doc.typ,
                doc.date_start_raw or "",
                doc.date_end_raw or "",
            ),
        )
        resource.update(
            {
                "status": defaults["status"],
                "type": self._local_type(doc),
                "subject": self._patient_ref(),
                "content": [{"attachment": self._attachment(doc)}],
            }
        )
        document_date = self._date(
            doc.first_value("DateTimeofDocument"),
            doc=doc,
            field="DateTimeofDocument",
        )
        if document_date:
            resource["date"] = document_date

        context: dict[str, Any] = {"encounter": [self._encounter_ref()]}
        period = self._period(
            doc.date_start_raw,
            doc.date_end_raw,
            doc=doc,
            field="DocumentReference.context.period",
        )
        if period:
            context["period"] = period
        resource["context"] = context

        identifiers = self._identifiers(
            doc,
            (("CisloZadanky", "cislo-zadanky"), ("CisloNalezu", "cislo-nalezu")),
        )
        if identifiers:
            resource["identifier"] = identifiers

        extensions = [
            self._raw_document_extension(doc),
            self._source_file_extension(),
        ]
        self._append_optional(
            extensions, self._relative_datetime_extension(doc=doc)
        )
        resource["extension"] = extensions
        return resource

    def _diagnostic_report(self, doc: RawDocument) -> dict:
        defaults = self._defaults("DiagnosticReport")
        resource = self._base(
            "DiagnosticReport",
            self._rid("dr", doc.index, doc.typ, doc.date_start_raw or ""),
        )
        resource.update(
            {
                "status": defaults["status"],
                "code": self._local_type(doc),
                "subject": self._patient_ref(),
                "encounter": self._encounter_ref(),
            }
        )
        effective = self._date(
            doc.first_value("DatumVysetreni"),
            doc=doc,
            field="DatumVysetreni",
        )
        if effective:
            resource["effectiveDateTime"] = effective
        issued = self._date(doc.first_value("DatumNalezu"), doc=doc, field="DatumNalezu")
        if issued:
            resource["issued"] = issued

        identifiers = self._identifiers(
            doc,
            (("CisloNalezu", "cislo-nalezu"), ("CisloZadanky", "cislo-zadanky")),
        )
        if identifiers:
            resource["identifier"] = identifiers

        performer = doc.first_value("ProvadejiciPracoviste")
        if performer:
            resource["performer"] = [{"display": performer}]
        interpreter = doc.first_value("LekarJmeno")
        if interpreter:
            resource["resultsInterpreter"] = [{"display": interpreter}]

        text = doc.first_value("Text")
        if text is not None and text != "":
            resource["conclusion"] = text

        resource["presentedForm"] = [self._attachment(doc)]

        extensions = [
            self._raw_document_extension(doc),
            self._source_file_extension(),
        ]
        self._append_optional(
            extensions, self._relative_datetime_extension(doc=doc)
        )
        self._append_optional(
            extensions,
            self._relative_datetime_extension(
                start=doc.first_value("DatumVysetreni"),
                end=doc.first_value("DatumNalezu"),
            ),
        )
        resource["extension"] = extensions
        return resource

    def _service_request(self, doc: RawDocument) -> dict:
        defaults = self._defaults("ServiceRequest")
        resource = self._base(
            "ServiceRequest",
            self._rid("sr", doc.index, doc.typ, doc.date_start_raw or ""),
        )
        resource.update(
            {
                "status": defaults["status"],
                "intent": defaults["intent"],
                "subject": self._patient_ref(),
                "encounter": self._encounter_ref(),
            }
        )
        name = doc.first_value("NazevVysetreni")
        if name is not None and name != "":
            resource["code"] = {"text": name}

        authored = self._date(
            doc.first_value("DateTimeofDocument"),
            doc=doc,
            field="DateTimeofDocument",
        )
        if authored:
            resource["authoredOn"] = authored
        occurrence = self._date(doc.first_value("DTOdberu"), doc=doc, field="DTOdberu")
        if occurrence:
            resource["occurrenceDateTime"] = occurrence

        identifiers = self._identifiers(doc, (("CisloZadanky", "cislo-zadanky"),))
        if identifiers:
            resource["identifier"] = identifiers
        requester = doc.first_value("ZadajiciPracoviste")
        if requester:
            resource["requester"] = {"display": requester}

        reasons = self._reason_codes(doc, ("DGH", "DG"))
        if reasons:
            resource["reasonCode"] = reasons

        extensions = [
            self._raw_document_extension(doc),
            self._source_file_extension(),
        ]
        self._append_optional(
            extensions, self._relative_datetime_extension(doc=doc)
        )
        self._append_optional(
            extensions,
            self._relative_datetime_extension(start=doc.first_value("DTOdberu")),
        )
        resource["extension"] = extensions
        return resource

    def _ris_procedure(self, doc: RawDocument) -> dict:
        defaults = self._defaults("Procedure")
        resource = self._base(
            "Procedure",
            self._rid("proc", doc.index, doc.typ, doc.date_start_raw or ""),
        )
        resource.update(
            {
                "status": defaults["status"],
                "subject": self._patient_ref(),
                "encounter": self._encounter_ref(),
            }
        )
        name = doc.first_value("NazevVysetreni")
        if name is not None and name != "":
            resource["code"] = {"text": name}

        performed = self._date(
            doc.first_value("DateTimeofDocument"),
            doc=doc,
            field="DateTimeofDocument",
        )
        if performed:
            resource["performedDateTime"] = performed
        if "code" in resource and "performedDateTime" in resource:
            self._apply_profile(resource, EU_PROFILES["Procedure"])

        identifiers = self._identifiers(doc, (("CisloZadanky", "cislo-zadanky"),))
        if identifiers:
            resource["identifier"] = identifiers

        reasons = self._reason_codes(doc, ("DGH", "DG"))
        if reasons:
            resource["reasonCode"] = reasons

        extensions = [
            self._raw_document_extension(doc),
            self._source_file_extension(),
        ]
        self._append_optional(
            extensions, self._relative_datetime_extension(doc=doc)
        )
        resource["extension"] = extensions
        return resource

    def _surgery_procedure(self, doc: RawDocument) -> dict:
        defaults = self._defaults("Procedure")
        resource = self._base("Procedure", self._rid("proc-surg", doc.index, doc.typ))
        resource.update(
            {
                "status": defaults["status"],
                "subject": self._patient_ref(),
                "encounter": self._encounter_ref(),
            }
        )
        name = doc.first_value("OperaceNazev")
        if name is not None and name != "":
            resource["code"] = {"text": name}

        period = self._period(
            doc.first_value("DTOperace"),
            doc.first_value("DTOperaceKonec"),
            doc=doc,
            field="Procedure.performedPeriod",
        )
        if period:
            resource["performedPeriod"] = period
        if "code" in resource and "performedPeriod" in resource:
            self._apply_profile(resource, EU_PROFILES["Procedure"])

        reasons = self._reason_codes(doc, ("DGOperacni", "DGOperace"))
        if reasons:
            resource["reasonCode"] = reasons

        note = doc.first_value("OperacniNalez")
        if note is not None and note != "":
            resource["note"] = [{"text": note}]

        extensions = [self._source_file_extension()]
        self._append_optional(
            extensions, self._relative_datetime_extension(doc=doc)
        )
        self._append_optional(
            extensions,
            self._relative_datetime_extension(
                start=doc.first_value("DTOperace"),
                end=doc.first_value("DTOperaceKonec"),
            ),
        )
        for key in (
            "OperaceNazev",
            "DTOperace",
            "DTOperaceKonec",
            "DGOperacni",
            "DGOperace",
            "OperacniNalez",
            "OperaceTyp",
            "OperaceDruh",
            "KrevniZtrata",
            "PolohaPacienta",
            "ZaludecniSonda",
            "NeutrEl",
        ):
            for value in doc.item_values(key):
                if value != "":
                    extensions.append(self._source_field_extension(key, value))
        resource["extension"] = extensions
        return resource

    def _medication_request(self, doc: RawDocument) -> dict | None:
        defaults = self._defaults("MedicationRequest")
        atc = doc.first_value("ATC")
        name = doc.first_value("LekNazev")
        medication: dict[str, Any] = {}
        if atc is not None and atc != "":
            medication["coding"] = [{"system": ATC_CZ_SYS, "code": atc}]
        if name is not None and name != "":
            medication["text"] = name
        if not medication:
            self._error(
                "medication-missing",
                "RCP.Lek nemá ATC ani LekNazev; MedicationRequest se nevytváří",
                doc=doc,
            )
            return None

        resource = self._base(
            "MedicationRequest",
            self._rid("med", doc.index, doc.typ, doc.date_start_raw or ""),
        )
        resource.update(
            {
                "status": defaults["status"],
                "intent": defaults["intent"],
                "medicationCodeableConcept": medication,
                "subject": self._patient_ref(),
                "encounter": self._encounter_ref(),
            }
        )
        self._apply_profile(resource, EU_PROFILES["MedicationRequest"])
        authored = self._date(
            doc.first_value("DateTimeofDocument"),
            doc=doc,
            field="DateTimeofDocument",
        )
        if authored:
            resource["authoredOn"] = authored

        dosage = doc.first_value("Davkovani")
        if dosage is not None and dosage != "":
            resource["dosageInstruction"] = [{"text": dosage}]

        quantity = _parse_decimal(doc.first_value("PocetBaleni"))
        if quantity is not None:
            resource["dispenseRequest"] = {"quantity": {"value": quantity}}

        reasons = self._reason_codes(doc, ("DG",))
        if reasons:
            resource["reasonCode"] = reasons

        identifiers = self._identifiers(doc, (("LekKod", "lek-kod"),))
        if identifiers:
            resource["identifier"] = identifiers

        extensions = [
            self._raw_document_extension(doc),
            self._source_file_extension(),
        ]
        self._append_optional(
            extensions, self._relative_datetime_extension(doc=doc)
        )
        resource["extension"] = extensions
        return resource

    def _allergy_intolerance(self, doc: RawDocument) -> dict:
        resource = self._base(
            "AllergyIntolerance",
            self._rid("allergy", doc.index, doc.typ, doc.date_start_raw or ""),
        )
        resource.update(
            {
                "patient": self._patient_ref(),
                "encounter": self._encounter_ref(),
            }
        )
        recorded = self._date(
            doc.first_value("DateTimeofDocument"),
            doc=doc,
            field="DateTimeofDocument",
        )
        if recorded:
            resource["recordedDate"] = recorded

        content = doc.content
        if content != "":
            resource["code"] = {"text": content}
            self._apply_profile(resource, EU_PROFILES["AllergyIntolerance"])

        extensions = [
            self._raw_document_extension(doc),
            self._source_file_extension(),
        ]
        self._append_optional(
            extensions, self._relative_datetime_extension(doc=doc)
        )
        resource["extension"] = extensions
        return resource

    # ------------------------------------------------------------------
    # vitální funkce
    # ------------------------------------------------------------------
    def _vital_category(self) -> list[dict]:
        return [
            {
                "coding": [
                    {
                        "system": OBSERVATION_CATEGORY_SYS,
                        "code": "vital-signs",
                        "display": "Vital Signs",
                    }
                ],
                "text": "Vital Signs",
            }
        ]

    def _vital_observations(self, doc: RawDocument) -> list[dict]:
        out: list[dict] = []
        for key in VITAL_KEYS:
            if key == "Systolicky":
                out.extend(self._blood_pressure_observations(doc))
                continue
            if key == "Diastolicky":
                continue
            for occurrence, item in enumerate(doc.items_with_key(key)):
                if item.value == "":
                    continue
                out.append(
                    self._single_vital_observation(
                        doc, key, occurrence, item.value
                    )
                )
        return out

    def _single_vital_observation(
        self,
        doc: RawDocument,
        key: str,
        occurrence: int,
        raw: str,
        loinc: str | None = None,
        include_loinc: bool = True,
    ) -> dict:
        defaults = self._defaults("Observation")
        _, unit, ucum = VITAL_DEFINITIONS[key]
        if include_loinc and loinc is None:
            loinc = VITAL_DEFINITIONS[key][0]
        resource = self._base(
            "Observation",
            self._rid("obs", doc.index, key, occurrence),
        )
        code: dict[str, Any] = {"text": key}
        if include_loinc:
            code["coding"] = [{"system": LOINC_SYS, "code": loinc}]
        resource.update(
            {
                "status": defaults["status"],
                "code": code,
                "category": self._vital_category(),
                "subject": self._patient_ref(),
                "encounter": self._encounter_ref(),
            }
        )
        effective = self._date(
            doc.first_value("DateTimeofDocument"),
            doc=doc,
            field="DateTimeofDocument",
        )
        if effective:
            resource["effectiveDateTime"] = effective
        value = _parse_decimal(raw)
        if value is not None:
            resource["valueQuantity"] = {
                "value": value,
                "unit": unit,
                "system": UCUM_SYS,
                "code": ucum,
            }
            if include_loinc:
                self._apply_profile(resource, VITALSIGNS_PROFILE)
        else:
            resource["valueString"] = raw
        extensions = [
            self._source_field_extension(key, raw),
            self._source_file_extension(),
        ]
        self._append_optional(
            extensions, self._relative_datetime_extension(doc=doc)
        )
        resource["extension"] = extensions
        return resource

    def _blood_pressure_observations(self, doc: RawDocument) -> list[dict]:
        systolic = [
            item for item in doc.items_with_key("Systolicky") if item.value != ""
        ]
        diastolic = [
            item for item in doc.items_with_key("Diastolicky") if item.value != ""
        ]
        out: list[dict] = []
        for occurrence in range(max(len(systolic), len(diastolic))):
            s = systolic[occurrence] if occurrence < len(systolic) else None
            d = diastolic[occurrence] if occurrence < len(diastolic) else None
            if s is None or d is None:
                key = "Systolicky" if s is not None else "Diastolicky"
                item = s if s is not None else d
                out.append(
                    self._single_vital_observation(
                        doc, key, occurrence, item.value, include_loinc=False
                    )
                )
                continue
            systolic_value = _parse_decimal(s.value)
            diastolic_value = _parse_decimal(d.value)
            if systolic_value is None or diastolic_value is None:
                out.append(
                    self._single_vital_observation(
                        doc, "Systolicky", occurrence, s.value, include_loinc=False
                    )
                )
                out.append(
                    self._single_vital_observation(
                        doc, "Diastolicky", occurrence, d.value, include_loinc=False
                    )
                )
                continue

            defaults = self._defaults("Observation")
            resource = self._base(
                "Observation",
                self._rid("obs-bp", doc.index, occurrence),
            )
            resource.update(
                {
                    "status": defaults["status"],
                    "code": {
                        "coding": [{"system": LOINC_SYS, "code": BP_LOINC}],
                        "text": "Krevní tlak",
                    },
                    "category": self._vital_category(),
                    "subject": self._patient_ref(),
                    "encounter": self._encounter_ref(),
                    "component": [
                        {
                            "code": {
                                "coding": [{"system": LOINC_SYS, "code": "8480-6"}]
                            },
                            "valueQuantity": {
                                "value": systolic_value,
                                "unit": "mm[Hg]",
                                "system": UCUM_SYS,
                                "code": "mm[Hg]",
                            },
                        },
                        {
                            "code": {
                                "coding": [{"system": LOINC_SYS, "code": "8462-4"}]
                            },
                            "valueQuantity": {
                                "value": diastolic_value,
                                "unit": "mm[Hg]",
                                "system": UCUM_SYS,
                                "code": "mm[Hg]",
                            },
                        },
                    ],
                }
            )
            effective = self._date(
                doc.first_value("DateTimeofDocument"),
                doc=doc,
                field="DateTimeofDocument",
            )
            if effective:
                resource["effectiveDateTime"] = effective
            extensions = [
                self._source_field_extension("Systolicky", s.value),
                self._source_field_extension("Diastolicky", d.value),
                self._source_file_extension(),
            ]
            self._append_optional(
                extensions, self._relative_datetime_extension(doc=doc)
            )
            resource["extension"] = extensions
            self._apply_profile(resource, VITALSIGNS_PROFILE)
            out.append(resource)
        return out

    # ------------------------------------------------------------------
    # diagnózy
    # ------------------------------------------------------------------
    def _add_dg_conditions(self, doc: RawDocument) -> None:
        for key in DG_KEYS:
            for occurrence, item in enumerate(doc.items_with_key(key)):
                if item.value.strip() == "":
                    continue
                self._add(
                    self._condition_from_item(
                        item.value,
                        doc=doc,
                        field=key,
                        occurrence=occurrence,
                        display=doc.first_value("DGHText") if key == "DGH" else None,
                    )
                )

    def _condition_from_item(
        self,
        raw: str,
        doc: RawDocument,
        field: str,
        occurrence: int,
        display: str | None,
    ) -> dict:
        code = _normalize_mkn10(raw)
        identity = code or f"text:{raw}"
        resource = self._base(
            "Condition",
            self._rid("cond", doc.index, field, occurrence, identity),
        )
        resource.update(
            {
                "code": self._mkn10_codeable(raw, display),
                "subject": self._patient_ref(),
                "encounter": self._encounter_ref(),
            }
        )
        self._apply_profile(resource, EU_PROFILES["Condition"])
        recorded = self._date(
            doc.first_value("DateTimeofDocument"),
            doc=doc,
            field="DateTimeofDocument",
        )
        if recorded:
            resource["recordedDate"] = recorded
        extensions = [
            self._source_field_extension(field, raw),
            self._source_file_extension(),
        ]
        self._append_optional(
            extensions, self._relative_datetime_extension(doc=doc)
        )
        resource["extension"] = extensions
        return resource

    def _redcap_condition(self, raw: str) -> dict:
        assert self.patient is not None
        code = _normalize_mkn10(raw)
        identity = code or f"text:{raw}"
        resource = self._base(
            "Condition",
            self._rid("cond-redcap", identity),
        )
        resource.update(
            {
                "code": self._mkn10_codeable(raw, None),
                "subject": self._patient_ref(),
                "encounter": self._encounter_ref(),
            }
        )
        self._apply_profile(resource, EU_PROFILES["Condition"])
        operation = self.patient.operation
        surgery_date = self._date(
            operation.attrs.get("op_start"),
            field="op_start",
        )
        if surgery_date:
            resource["recordedDate"] = surgery_date
        extensions = [
            self._source_field_extension("REDCap@dg", raw),
            self._source_file_extension(),
        ]
        self._append_optional(
            extensions,
            self._relative_datetime_extension(start=operation.attrs.get("op_start")),
        )
        resource["extension"] = extensions
        return resource
