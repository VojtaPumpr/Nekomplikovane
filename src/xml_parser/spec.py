"""Správa explicitních specifikací parseru.

Spec soubory jsou součástí zdrojového stromu a jsou určené k ručnímu doplnění.
Parser do nich zapisuje pouze nové ``TypDokumentu`` a ``Item@Key``, a to vždy
jako ``unmapped``. Nikdy sám nevytváří náhradní mapování.
"""

from __future__ import annotations

import json
import os
import tempfile
from datetime import date
from pathlib import Path
from typing import Iterable

from .model import Issue, RawPatient


DEFAULT_SPEC_DIR = Path(__file__).resolve().parent / "spec"


def _load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"Spec soubor musí být JSON objekt: {path}")
    return value


def _write_json_atomic(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


class SpecManager:
    def __init__(self, spec_dir: Path | None = None, update: bool = True) -> None:
        self.spec_dir = Path(spec_dir) if spec_dir else DEFAULT_SPEC_DIR
        self.update = update
        self._paths = {
            "document_types": self.spec_dir / "document_types.json",
            "item_keys": self.spec_dir / "item_keys.json",
            "code_mappings": self.spec_dir / "code_mappings.json",
            "fhir_defaults": self.spec_dir / "fhir_defaults.json",
            "dataset": self.spec_dir / "dataset.json",
        }
        for path in self._paths.values():
            if not path.exists():
                raise FileNotFoundError(f"Chybí spec soubor: {path}")

        self.document_types = _load_json(self._paths["document_types"])
        self.item_keys = _load_json(self._paths["item_keys"])
        self.code_mappings = _load_json(self._paths["code_mappings"])
        self.fhir_defaults = _load_json(self._paths["fhir_defaults"])
        self.dataset = _load_json(self._paths["dataset"])
        self.dirty = False

    # ------------------------------------------------------------------
    # čtení specifikace
    # ------------------------------------------------------------------
    @property
    def anchor(self) -> str:
        return str(self.dataset.get("anchor", ""))

    @property
    def timezone(self) -> str:
        return str(self.dataset.get("timezone", "Europe/Prague"))

    @property
    def base_url(self) -> str:
        return str(self.dataset.get("base_url", "https://mezi-radky.cz/fhir"))

    @property
    def version(self) -> str:
        return str(self.dataset.get("version", "1"))

    def _types(self) -> dict:
        value = self.document_types.get("types")
        if not isinstance(value, dict):
            raise ValueError("document_types.json musí mít objekt 'types'")
        return value

    def _keys(self) -> dict:
        value = self.item_keys.get("keys")
        if not isinstance(value, dict):
            raise ValueError("item_keys.json musí mít objekt 'keys'")
        return value

    def resources_for(self, typ: str) -> list[str]:
        entry = self._types().get(typ)
        if not isinstance(entry, dict):
            return []
        resources = entry.get("resources")
        if not isinstance(resources, list):
            return []
        return [str(value) for value in resources]

    def is_known_type(self, typ: str) -> bool:
        entry = self._types().get(typ)
        return isinstance(entry, dict) and entry.get("status") == "mapped"

    def is_known_key(self, key: str) -> bool:
        entry = self._keys().get(key)
        return isinstance(entry, dict) and entry.get("status") in {"mapped", "raw"}

    def structural_defaults(self, resource_type: str) -> dict:
        value = self.fhir_defaults.get(resource_type)
        if not isinstance(value, dict):
            raise ValueError(
                f"fhir_defaults.json nemá strukturální minimum pro {resource_type!r}"
            )
        return value

    def code_mapping(self, typ: str, field: str, value: str) -> dict | None:
        by_type = self.code_mappings.get(typ)
        if not isinstance(by_type, dict):
            return None
        by_field = by_type.get(field)
        if not isinstance(by_field, dict):
            return None
        mapped = by_field.get(value)
        if isinstance(mapped, dict) and mapped.get("system") and mapped.get("code"):
            return {"system": str(mapped["system"]), "code": str(mapped["code"])}
        return None

    def spec_summary(self) -> dict:
        types = self._types()
        keys = self._keys()
        return {
            "document_types_total": len(types),
            "document_types_mapped": sum(
                1 for entry in types.values() if entry.get("status") == "mapped"
            ),
            "document_types_unmapped": sorted(
                key
                for key, entry in types.items()
                if entry.get("status") != "mapped"
            ),
            "item_keys_total": len(keys),
            "item_keys_mapped": sum(
                1 for entry in keys.values() if entry.get("status") in {"mapped", "raw"}
            ),
            "item_keys_unmapped": sorted(
                key
                for key, entry in keys.items()
                if entry.get("status") not in {"mapped", "raw"}
            ),
        }

    # ------------------------------------------------------------------
    # registrace nových ID
    # ------------------------------------------------------------------
    def register_patients(self, patients: Iterable[RawPatient]) -> list[Issue]:
        issues: list[Issue] = []
        seen_types: set[str] = set()
        seen_keys: set[str] = set()
        types = self._types()
        keys = self._keys()

        for patient in patients:
            for doc in patient.operation.documents:
                typ = doc.typ
                if typ and typ not in seen_types and typ not in types:
                    seen_types.add(typ)
                    types[typ] = {
                        "resources": [],
                        "status": "unmapped",
                        "first_seen": date.today().isoformat(),
                        "source_file": patient.source_file.name,
                        "note": "Doplnit explicitní mapování v document_types.json.",
                    }
                    self.dirty = True
                    issues.append(
                        Issue(
                            "error",
                            "unknown-document-type",
                            f"Neznámý TypDokumentu {typ!r}; ID bylo přidáno do document_types.json",
                            patient.source_file.name,
                            document=doc.index,
                            key=typ,
                        )
                    )
                elif typ and typ in types and types[typ].get("status") != "mapped":
                    if typ not in seen_types:
                        seen_types.add(typ)
                        issues.append(
                            Issue(
                                "error",
                                "unmapped-document-type",
                                f"TypDokumentu {typ!r} je ve spec, ale nemá mapování",
                                patient.source_file.name,
                                document=doc.index,
                                key=typ,
                            )
                        )

                for item in doc.items:
                    key = item.key
                    if not key:
                        continue
                    if key not in seen_keys and key not in keys:
                        seen_keys.add(key)
                        keys[key] = {
                            "targets": [],
                            "status": "unmapped",
                            "first_seen": date.today().isoformat(),
                            "source_file": patient.source_file.name,
                            "note": "Doplnit explicitní cíl v item_keys.json.",
                        }
                        self.dirty = True
                        issues.append(
                            Issue(
                                "warning",
                                "unknown-item-key",
                                f"Neznámý Item@Key {key!r}; klíč byl přidán do item_keys.json",
                                patient.source_file.name,
                                document=doc.index,
                                key=key,
                            )
                        )
                    elif key in keys and keys[key].get("status") not in {"mapped", "raw"}:
                        if key not in seen_keys:
                            seen_keys.add(key)
                            issues.append(
                                Issue(
                                    "warning",
                                    "unmapped-item-key",
                                    f"Item@Key {key!r} je ve spec, ale nemá mapování",
                                    patient.source_file.name,
                                    document=doc.index,
                                    key=key,
                                )
                            )
        return issues

    def save(self) -> None:
        if not self.dirty:
            return
        _write_json_atomic(self._paths["document_types"], self.document_types)
        _write_json_atomic(self._paths["item_keys"], self.item_keys)
        self.dirty = False
