"""Strukturální validace vygenerovaných Bundle.

Nejde o náhradu oficiálního FHIR validátoru. Kontroluje chyby mapování:
neplatná ID, nerozřešené reference, obrácené periody, chybějící povinná pole
a rozbitý base64.
"""

from __future__ import annotations

import base64
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from .model import Issue

FHIR_ID_RE = re.compile(r"^[A-Za-z0-9\-\.]{1,64}$")
DATE_RE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
PLACEHOLDER_RE = re.compile(r"^\[.*\]$")

VALID_STATUS = {
    "DocumentReference": {"current", "superseded", "entered-in-error"},
    "DiagnosticReport": {
        "registered",
        "partial",
        "preliminary",
        "final",
        "amended",
        "corrected",
        "appended",
        "cancelled",
        "entered-in-error",
        "unknown",
    },
    "Observation": {
        "registered",
        "preliminary",
        "final",
        "amended",
        "corrected",
        "cancelled",
        "entered-in-error",
        "unknown",
    },
    "Encounter": {
        "planned",
        "arrived",
        "triaged",
        "in-progress",
        "onleave",
        "finished",
        "cancelled",
        "entered-in-error",
        "unknown",
    },
    "MedicationRequest": {
        "active",
        "on-hold",
        "cancelled",
        "completed",
        "entered-in-error",
        "stopped",
        "draft",
        "unknown",
    },
    "ServiceRequest": {
        "draft",
        "active",
        "on-hold",
        "revoked",
        "completed",
        "entered-in-error",
        "unknown",
    },
    "Procedure": {
        "preparation",
        "in-progress",
        "not-done",
        "on-hold",
        "stopped",
        "completed",
        "entered-in-error",
        "unknown",
    },
}
VALID_INTENT = {
    "MedicationRequest": {
        "proposal",
        "plan",
        "order",
        "original-order",
        "reflex-order",
        "filler-order",
        "instance-order",
        "option",
    },
    "ServiceRequest": {
        "proposal",
        "plan",
        "directive",
        "order",
        "original-order",
        "reflex-order",
        "filler-order",
        "instance-order",
        "option",
    },
}


def _issue(severity: str, code: str, message: str, source: str | None = None) -> Issue:
    return Issue(severity, code, message, file=source)


def _walk(value: Any) -> Iterable[Any]:
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk(child)


def _check_periods(value: Any, source: str) -> list[Issue]:
    issues: list[Issue] = []
    for node in _walk(value):
        if not isinstance(node, dict):
            continue
        start = node.get("start")
        end = node.get("end")
        if not isinstance(start, str) or not isinstance(end, str):
            continue
        try:
            start_dt = datetime.fromisoformat(start.replace("Z", "+00:00"))
            end_dt = datetime.fromisoformat(end.replace("Z", "+00:00"))
        except ValueError:
            continue
        if end_dt < start_dt:
            issues.append(
                _issue(
                    "error",
                    "period-end-before-start",
                    f"Period má end < start ({start} .. {end})",
                    source,
                )
            )
    return issues


def _check_placeholders(value: Any, source: str) -> list[Issue]:
    issues: list[Issue] = []
    for node in _walk(value):
        if not isinstance(node, dict):
            continue
        identifier_value = node.get("value")
        if isinstance(identifier_value, str) and PLACEHOLDER_RE.match(identifier_value):
            issues.append(
                _issue(
                    "error",
                    "identifier-placeholder",
                    f"Identifier.value obsahuje placeholder {identifier_value!r}",
                    source,
                )
            )
    return issues


def _attachment_issues(resource: dict, source: str) -> list[Issue]:
    issues: list[Issue] = []
    attachments: list[dict] = []
    if resource.get("resourceType") == "DocumentReference":
        for content in resource.get("content") or []:
            if isinstance(content, dict) and isinstance(content.get("attachment"), dict):
                attachments.append(content["attachment"])
    elif resource.get("resourceType") == "DiagnosticReport":
        for attachment in resource.get("presentedForm") or []:
            if isinstance(attachment, dict):
                attachments.append(attachment)

    for attachment in attachments:
        data = attachment.get("data")
        if data is None:
            continue
        try:
            decoded = base64.b64decode(data, validate=True)
        except Exception as exc:
            issues.append(
                _issue("error", "attachment-base64", f"Neplatný base64 v attachment: {exc}", source)
            )
            continue
        size = attachment.get("size")
        if isinstance(size, int) and size != len(decoded):
            issues.append(
                _issue(
                    "warning",
                    "attachment-size-mismatch",
                    f"Attachment.size={size}, ale data mají {len(decoded)} B",
                    source,
                )
            )
    return issues


def validate_bundle(bundle: dict, source: str | None = None) -> list[Issue]:
    source_name = source or "<memory>"
    issues: list[Issue] = []
    if bundle.get("resourceType") != "Bundle":
        return [_issue("error", "not-a-bundle", "Objekt není Bundle", source_name)]
    if bundle.get("type") != "transaction":
        issues.append(_issue("error", "bundle-type", "Bundle.type musí být 'transaction'", source_name))

    entries = bundle.get("entry")
    if not isinstance(entries, list) or not entries:
        return issues + [_issue("error", "bundle-empty", "Bundle nemá entry", source_name)]

    ids: set[tuple[str, str]] = set()
    full_urls: set[str] = set()
    request_urls: set[str] = set()

    for entry in entries:
        if not isinstance(entry, dict):
            issues.append(_issue("error", "entry-not-object", "Bundle.entry není objekt", source_name))
            continue
        resource = entry.get("resource")
        if not isinstance(resource, dict):
            issues.append(_issue("error", "entry-resource-missing", "Bundle.entry nemá resource", source_name))
            continue

        resource_type = resource.get("resourceType")
        resource_id = resource.get("id")
        if not resource_type or not isinstance(resource_type, str):
            issues.append(_issue("error", "resource-type-missing", "Resource nemá resourceType", source_name))
            continue
        if not resource_id or not isinstance(resource_id, str) or not FHIR_ID_RE.match(resource_id):
            issues.append(
                _issue(
                    "error",
                    "resource-id-invalid",
                    f"Neplatné id {resource_id!r} u {resource_type}",
                    source_name,
                )
            )
            continue
        key = (resource_type, resource_id)
        if key in ids:
            issues.append(
                _issue(
                    "error",
                    "resource-duplicate",
                    f"Duplicitní resource {resource_type}/{resource_id}",
                    source_name,
                )
            )
        ids.add(key)

        full_url = entry.get("fullUrl")
        if full_url:
            if full_url in full_urls:
                issues.append(
                    _issue("error", "fullurl-duplicate", f"Duplicitní fullUrl {full_url}", source_name)
                )
            full_urls.add(full_url)

        request = entry.get("request")
        if not isinstance(request, dict):
            issues.append(_issue("error", "request-missing", "Bundle.entry.request chybí", source_name))
        else:
            method = request.get("method")
            url = request.get("url")
            if method not in {"PUT", "POST"}:
                issues.append(
                    _issue("error", "request-method", f"Neplatná metoda {method!r}", source_name)
                )
            if not isinstance(url, str) or not url:
                issues.append(
                    _issue("error", "request-url", "Bundle.entry.request.url chybí", source_name)
                )
            else:
                if url in request_urls:
                    issues.append(
                        _issue(
                            "error",
                            "request-url-duplicate",
                            f"Duplicitní request.url {url}",
                            source_name,
                        )
                    )
                request_urls.add(url)
                if method == "PUT" and url != f"{resource_type}/{resource_id}":
                    issues.append(
                        _issue(
                            "error",
                            "request-url-mismatch",
                            f"PUT url {url!r} neodpovídá {resource_type}/{resource_id}",
                            source_name,
                        )
                    )

    for entry in entries:
        resource = entry.get("resource")
        if not isinstance(resource, dict):
            continue
        for node in _walk(resource):
            if not isinstance(node, dict):
                continue
            reference = node.get("reference")
            if not isinstance(reference, str):
                continue
            if reference.startswith(("urn:", "http://", "https://", "#")):
                continue
            if "/" not in reference:
                continue
            ref_type, ref_id = reference.split("/", 1)
            ref_id = ref_id.split("#", 1)[0]
            if (ref_type, ref_id) not in ids:
                issues.append(
                    _issue(
                        "error",
                        "reference-unresolved",
                        f"Reference {reference!r} neodkazuje na resource v bundlu",
                        source_name,
                    )
                )

    for entry in entries:
        resource = entry.get("resource")
        if not isinstance(resource, dict):
            continue
        resource_type = resource.get("resourceType")
        status = resource.get("status")
        if resource_type in VALID_STATUS and status not in VALID_STATUS[resource_type]:
            issues.append(
                _issue(
                    "error",
                    "status-invalid",
                    f"{resource_type}.status={status!r} není povoleno",
                    source_name,
                )
            )
        intent = resource.get("intent")
        if resource_type in VALID_INTENT and intent not in VALID_INTENT[resource_type]:
            issues.append(
                _issue(
                    "error",
                    "intent-invalid",
                    f"{resource_type}.intent={intent!r} není povoleno",
                    source_name,
                )
            )

        if resource_type == "Patient":
            if not resource.get("identifier"):
                issues.append(_issue("warning", "patient-identifier", "Patient nemá identifier", source_name))
            birth = resource.get("birthDate")
            if birth is not None and (not isinstance(birth, str) or not DATE_RE.match(birth)):
                issues.append(
                    _issue("error", "birthdate-format", f"Neplatné birthDate {birth!r}", source_name)
                )

        elif resource_type == "Encounter":
            if not resource.get("class"):
                issues.append(_issue("error", "encounter-class", "Encounter nemá class", source_name))
            if not resource.get("subject"):
                issues.append(_issue("error", "encounter-subject", "Encounter nemá subject", source_name))

        elif resource_type == "DocumentReference":
            if not resource.get("subject"):
                issues.append(_issue("error", "document-subject", "DocumentReference nemá subject", source_name))
            if not resource.get("content"):
                issues.append(_issue("error", "document-content", "DocumentReference nemá content", source_name))
            issues.extend(_attachment_issues(resource, source_name))

        elif resource_type == "DiagnosticReport":
            if not resource.get("code"):
                issues.append(_issue("error", "report-code", "DiagnosticReport nemá code", source_name))
            if not resource.get("subject"):
                issues.append(_issue("error", "report-subject", "DiagnosticReport nemá subject", source_name))
            issues.extend(_attachment_issues(resource, source_name))

        elif resource_type == "Observation":
            if not resource.get("code"):
                issues.append(_issue("error", "observation-code", "Observation nemá code", source_name))
            if not resource.get("subject"):
                issues.append(_issue("error", "observation-subject", "Observation nemá subject", source_name))

        elif resource_type == "Condition":
            if not resource.get("subject"):
                issues.append(_issue("error", "condition-subject", "Condition nemá subject", source_name))
            if not resource.get("code"):
                issues.append(_issue("error", "condition-code", "Condition nemá code", source_name))

        elif resource_type == "MedicationRequest":
            if not resource.get("subject"):
                issues.append(_issue("error", "medication-subject", "MedicationRequest nemá subject", source_name))
            if not any(key.startswith("medication") for key in resource):
                issues.append(
                    _issue("error", "medication-code", "MedicationRequest nemá medication[x]", source_name)
                )

        elif resource_type == "ServiceRequest":
            if not resource.get("subject"):
                issues.append(_issue("error", "service-subject", "ServiceRequest nemá subject", source_name))

        elif resource_type == "Procedure":
            if not resource.get("subject"):
                issues.append(_issue("error", "procedure-subject", "Procedure nemá subject", source_name))

        elif resource_type == "AllergyIntolerance":
            if not resource.get("patient"):
                issues.append(_issue("error", "allergy-patient", "AllergyIntolerance nemá patient", source_name))

        issues.extend(_check_periods(resource, source_name))
        issues.extend(_check_placeholders(resource, source_name))

    return issues


def validate_directory(directory: Path) -> list[Issue]:
    issues: list[Issue] = []
    if not directory.exists():
        return [_issue("error", "directory-missing", f"Adresář neexistuje: {directory}", str(directory))]
    for path in sorted(directory.glob("*.json")):
        if path.name == "index.json":
            continue
        try:
            with path.open("r", encoding="utf-8") as handle:
                value = json.load(handle)
        except (OSError, json.JSONDecodeError) as exc:
            issues.append(_issue("error", "json-read", f"Nelze načíst JSON: {exc}", path.name))
            continue
        if not isinstance(value, dict) or value.get("resourceType") != "Bundle":
            continue
        issues.extend(validate_bundle(value, path.name))
    return issues
