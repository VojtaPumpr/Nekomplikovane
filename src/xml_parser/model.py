"""Kanonický, bezztrátový model vstupního XML.

Model drží přesně to, co je v XML: všechny atributy, všechny ``Metadata/Item``
(včetně prázdných hodnot), ``Note``, ``Content`` a případné neznámé elementy.
Nic se zde nedopočítává ani nenahrazuje fallbackem.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True)
class Issue:
    """Jeden nález z parseru nebo validace."""

    severity: str  # "error" | "warning" | "info"
    code: str
    message: str
    file: str | None = None
    document: int | None = None
    key: str | None = None

    def as_dict(self) -> dict:
        out: dict = {
            "severity": self.severity,
            "code": self.code,
            "message": self.message,
        }
        if self.file is not None:
            out["file"] = self.file
        if self.document is not None:
            out["document"] = self.document
        if self.key is not None:
            out["key"] = self.key
        return out


@dataclass(slots=True)
class RawItem:
    """Jeden ``Metadata/Item`` přesně tak, jak je v XML."""

    key: str
    value: str
    index: int
    attrs: dict[str, str] = field(default_factory=dict)
    children: dict[str, list[str]] = field(default_factory=dict)

    @property
    def is_empty(self) -> bool:
        return self.value == ""

    def as_dict(self) -> dict:
        out: dict = {
            "key": self.key,
            "value": self.value,
            "index": self.index,
            "empty": self.is_empty,
        }
        if self.attrs:
            out["attrs"] = dict(self.attrs)
        if self.children:
            out["children"] = {key: list(values) for key, values in self.children.items()}
        return out


@dataclass(slots=True)
class RawDocument:
    """Jeden ``Document`` element."""

    index: int
    attrs: dict[str, str] = field(default_factory=dict)
    items: list[RawItem] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    contents: list[str] = field(default_factory=list)
    children: dict[str, list[str]] = field(default_factory=dict)

    @property
    def typ(self) -> str:
        return self.attrs.get("TypDokumentu", "")

    @property
    def reason(self) -> str | None:
        return self.attrs.get("Reason")

    @property
    def date_start_raw(self) -> str | None:
        return self.attrs.get("DateStart")

    @property
    def date_end_raw(self) -> str | None:
        return self.attrs.get("DateEnd")

    @property
    def note(self) -> str:
        return self.notes[0] if self.notes else ""

    @property
    def content(self) -> str:
        return self.contents[0] if self.contents else ""

    @property
    def mime_type(self) -> str | None:
        return self.first_value("MimeType")

    def item_values(self, key: str) -> list[str]:
        return [item.value for item in self.items if item.key == key]

    def items_with_key(self, key: str) -> list[RawItem]:
        return [item for item in self.items if item.key == key]

    def first_value(self, key: str) -> str | None:
        values = self.item_values(key)
        return values[0] if values else None

    def as_dict(self) -> dict:
        return {
            "index": self.index,
            "attrs": dict(self.attrs),
            "items": [item.as_dict() for item in self.items],
            "notes": list(self.notes),
            "contents": list(self.contents),
            "children": {key: list(values) for key, values in self.children.items()},
        }


@dataclass(slots=True)
class RawOperation:
    """``Operation`` element včetně ``REDCap`` a dokumentů."""

    attrs: dict[str, str] = field(default_factory=dict)
    redcap_attrs: dict[str, str] = field(default_factory=dict)
    documents: list[RawDocument] = field(default_factory=list)
    children: dict[str, list[str]] = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "attrs": dict(self.attrs),
            "redcap_attrs": dict(self.redcap_attrs),
            "documents": [doc.as_dict() for doc in self.documents],
            "children": {key: list(values) for key, values in self.children.items()},
        }


@dataclass(slots=True)
class RawPatient:
    """Jeden XML soubor = jeden pseudonymizovaný pacient."""

    pseudonym: str
    source_file: Path
    root_attrs: dict[str, str] = field(default_factory=dict)
    operation: RawOperation = field(default_factory=RawOperation)
    children: dict[str, list[str]] = field(default_factory=dict)

    @property
    def slug(self) -> str:
        return self.pseudonym.strip().lower()

    def as_dict(self) -> dict:
        return {
            "pseudonym": self.pseudonym,
            "source_file": str(self.source_file),
            "root_attrs": dict(self.root_attrs),
            "operation": self.operation.as_dict(),
            "children": {key: list(values) for key, values in self.children.items()},
        }
