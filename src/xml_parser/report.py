"""Report o průběhu parsování a kvalitě výstupu."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Iterable

from .build import BundleResult
from .model import Issue, RawPatient
from .spec import SpecManager


def _count_issues(issues: Iterable[Issue]) -> dict:
    severities = Counter(issue.severity for issue in issues)
    codes = Counter(issue.code for issue in issues)
    return {
        "severity": dict(severities),
        "codes": dict(codes.most_common()),
    }


def build_report(
    patients: list[RawPatient],
    results: list[BundleResult],
    issues: list[Issue],
    validation_issues: list[Issue],
    stats: dict,
    bundle_summary: dict,
    spec: SpecManager,
    version: str,
    anchor: str,
    base_url: str,
) -> dict:
    doc_types: Counter[str] = Counter()
    item_keys: Counter[str] = Counter()
    content_bytes = 0
    empty_content = 0
    missing_mime = 0
    missing_document_date = 0
    empty_item_values = 0
    placeholders = 0
    content_min = 0
    content_max = 0
    notes: Counter[str] = Counter()
    mimes: Counter[str] = Counter()

    for patient in patients:
        for doc in patient.operation.documents:
            doc_types[doc.typ] += 1
            content_bytes += len(doc.content.encode("utf-8"))
            if doc.content == "":
                empty_content += 1
            else:
                length = len(doc.content)
                content_min = length if content_min == 0 else min(content_min, length)
                content_max = max(content_max, length)
            if doc.mime_type is None or doc.mime_type == "":
                missing_mime += 1
            else:
                mimes[doc.mime_type] += 1
            if doc.first_value("DateTimeofDocument") in (None, ""):
                missing_document_date += 1
            if doc.note:
                notes[doc.note] += 1
            for item in doc.items:
                item_keys[item.key] += 1
                if item.value == "":
                    empty_item_values += 1
                if item.value.strip().startswith("[") and item.value.strip().endswith("]"):
                    placeholders += 1

    all_issues = list(issues) + list(validation_issues)
    issue_counts = _count_issues(all_issues)
    errors = [issue for issue in all_issues if issue.severity == "error"]

    return {
        "version": version,
        "anchor": anchor,
        "base_url": base_url,
        "dataset": {
            "files": len(patients),
            "documents": sum(doc_types.values()),
            "items": sum(item_keys.values()),
            "empty_item_values": empty_item_values,
            "content_bytes": content_bytes,
            "content_length_min": content_min,
            "content_length_max": content_max,
            "empty_content": empty_content,
            "missing_mime": missing_mime,
            "missing_document_date": missing_document_date,
            "placeholder_values": placeholders,
        },
        "document_types": dict(doc_types.most_common()),
        "item_keys": dict(item_keys.most_common()),
        "mime_types": dict(mimes.most_common()),
        "notes": dict(notes.most_common()),
        "resources": stats,
        "bundles": bundle_summary,
        "spec": spec.spec_summary(),
        "issues": issue_counts,
        "errors": [issue.as_dict() for issue in errors[:200]],
        "warnings": [
            issue.as_dict() for issue in all_issues if issue.severity == "warning"
        ][:500],
    }


def write_report(report: dict, out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "report.json"
    with json_path.open("w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
        handle.write("\n")

    md_path = out_dir / "report.md"
    dataset = report["dataset"]
    resources = report["resources"]
    issues = report["issues"]
    lines: list[str] = [
        "# Report parseru XML → FHIR",
        "",
        f"- **Verze:** {report['version']}",
        f"- **Anchor:** {report['anchor']} (D+0)",
        f"- **Base URL:** {report['base_url']}",
        f"- **Soubory:** {dataset['files']}",
        f"- **Dokumenty:** {dataset['documents']}",
        f"- **Itemy:** {dataset['items']}",
        f"- **Prázdné hodnoty Item:** {dataset['empty_item_values']}",
        f"- **Prázdný obsah:** {dataset['empty_content']}",
        f"- **Chybějící MimeType:** {dataset['missing_mime']}",
        f"- **Chybějící DateTimeofDocument:** {dataset['missing_document_date']}",
        f"- **Placeholdery:** {dataset['placeholder_values']}",
        f"- **Celkem resource:** {resources.get('resources', 0)}",
        f"- **Errory:** {issues['severity'].get('error', 0)}",
        f"- **Warningy:** {issues['severity'].get('warning', 0)}",
        "",
        "## Resource",
        "",
        "| Resource | Počet |",
        "|---|---:|",
    ]
    for key, value in sorted(resources.get("resource_counts", {}).items()):
        lines.append(f"| {key} | {value} |")

    lines += ["", "## Typy dokumentů", "", "| Typ | Počet |", "|---|---:|"]
    for key, value in report["document_types"].items():
        lines.append(f"| {key} | {value} |")

    lines += ["", "## Metadata Item klíče", "", "| Klíč | Počet |", "|---|---:|"]
    for key, value in report["item_keys"].items():
        lines.append(f"| {key} | {value} |")

    lines += ["", "## Nečastější warningy / errory", "", "| Kód | Počet |", "|---|---:|"]
    for key, value in list(issues.get("codes", {}).items())[:30]:
        lines.append(f"| {key} | {value} |")

    if report["errors"]:
        lines += ["", "## První errory", ""]
        for issue in report["errors"][:20]:
            location = issue.get("file") or ""
            if issue.get("document"):
                location += f"#doc{issue['document']}"
            lines.append(f"- `{issue['code']}` {location}: {issue['message']}")

    lines += ["", "## Bundly", ""]
    lines.append(f"- Počet bundlů: {report['bundles'].get('bundle_count', 0)}")
    lines.append(f"- Počet entry: {report['bundles'].get('entry_count', 0)}")
    lines.append(f"- Velikost JSON: {report['bundles'].get('bundle_bytes', 0)} B")
    lines.append(f"- NDJSON: `{report['bundles'].get('all_ndjson', '')}`")

    spec = report["spec"]
    lines += ["", "## Spec", ""]
    lines.append(f"- Typy dokumentů: {spec['document_types_mapped']}/{spec['document_types_total']} mapované")
    lines.append(f"- Item klíče: {spec['item_keys_mapped']}/{spec['item_keys_total']} mapované/raw")
    if spec["document_types_unmapped"]:
        lines.append(f"- Nemapované typy: {', '.join(spec['document_types_unmapped'])}")
    if spec["item_keys_unmapped"]:
        lines.append(f"- Nemapované klíče: {', '.join(spec['item_keys_unmapped'])}")

    with md_path.open("w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    return json_path, md_path
