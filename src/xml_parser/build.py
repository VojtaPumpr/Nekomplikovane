"""Sestavení FHIR Bundle z kanonického modelu."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Iterable

from .mapping import Mapper
from .model import Issue, RawPatient
from .spec import SpecManager


@dataclass(slots=True)
class BundleResult:
    pseudonym: str
    bundle: dict
    resources: list[dict]
    issues: list[Issue]


def code_system_resource(spec: SpecManager, base_url: str) -> dict:
    """CodeSystem for the local ``TypDokumentu`` codes used by the parser."""
    concepts = [
        {"code": typ}
        for typ, entry in sorted(spec.document_types.get("types", {}).items())
        if isinstance(entry, dict) and entry.get("status") == "mapped"
    ]
    return {
        "resourceType": "CodeSystem",
        "id": "typ-dokumentu",
        "language": "cs",
        "url": f"{base_url.rstrip('/')}/CodeSystem/typ-dokumentu",
        "version": spec.version,
        "name": "TypDokumentu",
        "title": "Typ dokumentu",
        "status": "active",
        "caseSensitive": True,
        "content": "fragment",
        "text": {
            "status": "generated",
            "div": (
                '<div xmlns="http://www.w3.org/1999/xhtml" '
                'xml:lang="cs" lang="cs"><p>CodeSystem typ-dokumentu</p></div>'
            ),
        },
        "concept": concepts,
    }


def make_bundle(
    patient: RawPatient,
    resources: list[dict],
    base_url: str,
    spec: SpecManager | None = None,
) -> dict:
    bundle_resources = list(resources)
    if spec is not None:
        bundle_resources.append(code_system_resource(spec, base_url))
    entries: list[dict] = []
    for resource in bundle_resources:
        resource_type = resource["resourceType"]
        resource_id = resource["id"]
        entries.append(
            {
                "fullUrl": f"{base_url.rstrip('/')}/{resource_type}/{resource_id}",
                "resource": resource,
                "request": {
                    "method": "PUT",
                    "url": f"{resource_type}/{resource_id}",
                },
            }
        )
    return {
        "resourceType": "Bundle",
        "id": f"bundle-{patient.slug}",
        "language": "cs",
        "type": "transaction",
        "entry": entries,
    }


def build_all(
    patients: Iterable[RawPatient],
    spec: SpecManager,
    anchor: date,
    tz,
    base_url: str,
    version: str,
) -> tuple[list[BundleResult], list[Issue], dict]:
    results: list[BundleResult] = []
    issues: list[Issue] = []
    resource_counts: dict[str, int] = {}
    document_count = 0

    for patient in patients:
        mapper = Mapper(
            spec=spec,
            anchor=anchor,
            tz=tz,
            base_url=base_url,
            version=version,
        )
        resources = mapper.build_patient(patient)
        bundle = make_bundle(patient, resources, base_url, spec=spec)
        results.append(BundleResult(patient.pseudonym, bundle, resources, mapper.issues))
        issues.extend(mapper.issues)
        document_count += len(patient.operation.documents)
        for resource in resources:
            resource_type = resource["resourceType"]
            resource_counts[resource_type] = resource_counts.get(resource_type, 0) + 1
        # Each bundle also carries the shared local CodeSystem.
        resource_counts["CodeSystem"] = resource_counts.get("CodeSystem", 0) + 1

    stats = {
        "patients": len(results),
        "documents": document_count,
        "resources": sum(resource_counts.values()),
        "resource_counts": dict(sorted(resource_counts.items())),
    }
    return results, issues, stats


def _json_dump(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def write_bundles(results: Iterable[BundleResult], out_dir: Path) -> dict:
    bundle_dir = out_dir / "fhir"
    bundle_dir.mkdir(parents=True, exist_ok=True)
    # Výstup je generovaný; odstraň staré bundly, aby load nenačetl stale data.
    for stale in bundle_dir.glob("*.json"):
        stale.unlink()
    all_path = bundle_dir / "all.ndjson"
    if all_path.exists():
        all_path.unlink()
    index: dict[str, str] = {}
    total_bytes = 0
    entry_count = 0
    with all_path.open("w", encoding="utf-8") as all_handle:
        for result in results:
            path = bundle_dir / f"{result.pseudonym}.json"
            _json_dump(path, result.bundle)
            total_bytes += path.stat().st_size
            entry_count += len(result.bundle.get("entry", []))
            index[result.pseudonym] = path.name
            all_handle.write(
                json.dumps(result.bundle, ensure_ascii=False, separators=(",", ":"))
            )
            all_handle.write("\n")
    summary = {
        "bundle_count": len(index),
        "entry_count": entry_count,
        "bundle_bytes": total_bytes,
        "all_ndjson": str(all_path),
        "pseudonyms": sorted(index),
    }
    _json_dump(bundle_dir / "index.json", {"bundles": index, **summary})
    return summary


def write_canonical(patients: Iterable[RawPatient], out_dir: Path) -> Path:
    path = out_dir / "canonical.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for patient in patients:
            handle.write(
                json.dumps(patient.as_dict(), ensure_ascii=False, separators=(",", ":"))
            )
            handle.write("\n")
    return path
