"""Načtení XML datasetu do bezztrátového kanonického modelu.

Parser záměrně neprovádí žádnou normalizaci hodnot. Vrací přesné atributy,
Itemy, Note a Content. Jediná kontrola je bezpečnostní (DOCTYPE/ENTITY,
velikost a hloubka XML).
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

from .model import Issue, RawDocument, RawItem, RawOperation, RawPatient

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_DEPTH = 20
PSEUDONYM_RE = re.compile(r"^(SYN-\d+)", re.IGNORECASE)


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _text(element: ET.Element) -> str:
    """Přesný text elementu, bez stripování."""
    return element.text if element.text is not None else ""


def _child(element: ET.Element | None, name: str) -> ET.Element | None:
    if element is None:
        return None
    for child in element:
        if _local(child.tag) == name:
            return child
    return None


def _children(element: ET.Element | None, name: str) -> list[ET.Element]:
    if element is None:
        return []
    return [child for child in element if _local(child.tag) == name]


def _unknown_children(element: ET.Element, known: set[str]) -> dict[str, list[str]]:
    """Neznámé potomky uloží jako název → seznam přesných textů."""
    out: dict[str, list[str]] = {}
    for child in element:
        name = _local(child.tag)
        if name in known:
            continue
        out.setdefault(name, []).append(_text(child))
    return out


def _max_depth(element: ET.Element, depth: int = 0) -> int:
    children = list(element)
    if not children:
        return depth
    return max(_max_depth(child, depth + 1) for child in children)


def _parse_item(element: ET.Element, index: int) -> RawItem:
    attrs = dict(element.attrib)
    return RawItem(
        key=attrs.get("Key", ""),
        value=_text(element),
        index=index,
        attrs=attrs,
        children=_unknown_children(element, set()),
    )


def _parse_document(
    element: ET.Element,
    index: int,
    file_name: str,
    issues: list[Issue],
) -> RawDocument:
    attrs = dict(element.attrib)
    if not attrs.get("TypDokumentu"):
        issues.append(
            Issue(
                "error",
                "document-type-missing",
                "Document nemá TypDokumentu",
                file_name,
                document=index,
            )
        )

    items: list[RawItem] = []
    metadata_elements = _children(element, "Metadata")
    item_index = 0
    for metadata in metadata_elements:
        for item_element in _children(metadata, "Item"):
            item = _parse_item(item_element, item_index)
            item_index += 1
            if not item.key:
                issues.append(
                    Issue(
                        "error",
                        "item-key-missing",
                        "Item nemá Key",
                        file_name,
                        document=index,
                    )
                )
            items.append(item)

    notes = [_text(note) for note in _children(element, "Note")]
    contents = [_text(content) for content in _children(element, "Content")]
    children = _unknown_children(element, {"Metadata", "Note", "Content"})
    for metadata in metadata_elements:
        for name, values in _unknown_children(metadata, {"Item"}).items():
            children.setdefault(f"Metadata/{name}", []).extend(values)

    return RawDocument(
        index=index,
        attrs=attrs,
        items=items,
        notes=notes,
        contents=contents,
        children=children,
    )


def parse_patient_bytes(raw: bytes, path: Path, issues: list[Issue]) -> RawPatient | None:
    file_name = path.name

    if len(raw) > MAX_FILE_BYTES:
        issues.append(
            Issue(
                "error",
                "file-too-large",
                f"Soubor je příliš velký ({len(raw)} B)",
                file_name,
            )
        )
        return None

    lowered = raw.lower()
    if b"<!doctype" in lowered or b"<!entity" in lowered:
        issues.append(
            Issue(
                "error",
                "xml-doctype",
                "XML obsahuje DOCTYPE/ENTITY – odmítnuto",
                file_name,
            )
        )
        return None

    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        issues.append(Issue("error", "xml-parse", f"Neplatné XML: {exc}", file_name))
        return None

    if _local(root.tag) != "PatientDocuments":
        issues.append(
            Issue(
                "error",
                "xml-root",
                f"Neočekávaný kořenový element {_local(root.tag)!r}",
                file_name,
            )
        )
        return None

    if _max_depth(root) > MAX_DEPTH:
        issues.append(Issue("error", "xml-depth", "XML je příliš hluboké", file_name))
        return None

    operation_element = _child(root, "Operation")
    if operation_element is None:
        issues.append(Issue("error", "operation-missing", "Chybí Operation", file_name))
        operation_element = ET.Element("Operation")

    redcap_element = _child(operation_element, "REDCap")
    documents: list[RawDocument] = []
    for document_index, document_element in enumerate(
        _children(operation_element, "Document"), start=1
    ):
        documents.append(
            _parse_document(document_element, document_index, file_name, issues)
        )

    match = PSEUDONYM_RE.match(path.stem)
    if match:
        pseudonym = match.group(1).upper()
    else:
        pseudonym = path.stem.split("_")[0]
        issues.append(
            Issue(
                "warning",
                "pseudonym-format",
                f"Neočekávaný název souboru: {path.name}",
                file_name,
            )
        )

    return RawPatient(
        pseudonym=pseudonym,
        source_file=path,
        root_attrs=dict(root.attrib),
        operation=RawOperation(
            attrs=dict(operation_element.attrib),
            redcap_attrs=dict(redcap_element.attrib) if redcap_element is not None else {},
            documents=documents,
            children=_unknown_children(operation_element, {"REDCap", "Document"}),
        ),
        children=_unknown_children(root, {"Operation"}),
    )


def parse_patient_file(path: Path, issues: list[Issue]) -> RawPatient | None:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        issues.append(Issue("error", "file-read", f"Nelze přečíst soubor: {exc}", path.name))
        return None
    return parse_patient_bytes(raw, path, issues)


def discover_xml(dataset_dir: Path) -> list[Path]:
    if not dataset_dir.exists():
        raise FileNotFoundError(f"Dataset neexistuje: {dataset_dir}")
    candidates: list[Path] = []
    for pattern in ("*.xml", "**/*.xml"):
        candidates.extend(dataset_dir.glob(pattern))
    return sorted({path.resolve() for path in candidates if path.is_file()})


def parse_dataset(
    dataset_dir: Path,
    limit: int | None = None,
    issues: list[Issue] | None = None,
) -> list[RawPatient]:
    issue_list = issues if issues is not None else []
    files = discover_xml(dataset_dir)
    if limit is not None:
        files = files[:limit]

    patients: list[RawPatient] = []
    for path in files:
        patient = parse_patient_file(path, issue_list)
        if patient is not None:
            patients.append(patient)
    return patients
