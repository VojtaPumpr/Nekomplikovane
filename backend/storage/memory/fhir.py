from __future__ import annotations

import copy
import json
import threading
from datetime import datetime, timezone
from pathlib import Path

REF_FIELDS = ("subject", "patient", "encounter", "context")


def _refs(resource: dict) -> set[str]:
    out = set()
    for f in REF_FIELDS:
        v = resource.get(f)
        if isinstance(v, dict) and "reference" in v:
            out.add(v["reference"])
        elif isinstance(v, dict) and isinstance(v.get("encounter"), list):  # DocumentReference.context
            out.update(e.get("reference") for e in v["encounter"] if e.get("reference"))
    return out


class InMemoryFhirRepository:
    """Versioned in-memory FHIR store (every put = new version, history kept).

    Optional persistence: one JSON file with all versions (demo fallback when IRIS is
    not available, ``data/store/fhir.json``).
    """

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else None
        self._lock = threading.RLock()
        self._versions: dict[tuple[str, str], list[dict]] = {}
        if self.path and self.path.exists():
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            self._versions = {tuple(k.split("/", 1)): v for k, v in raw.items()}  # type: ignore[misc]

    def flush(self) -> None:
        if not self.path:
            return
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            data = {f"{t}/{i}": v for (t, i), v in self._versions.items()}
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.path)

    def put(self, resource: dict, flush: bool = True) -> dict:
        with self._lock:
            key = (resource["resourceType"], resource["id"])
            versions = self._versions.setdefault(key, [])
            res = copy.deepcopy(resource)
            res["meta"] = {
                **(res.get("meta") or {}),
                "versionId": str(len(versions) + 1),
                "lastUpdated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
            }
            versions.append(res)
            if flush:
                self.flush()
            return copy.deepcopy(res)

    def put_bundle(self, bundle: dict) -> list[dict]:
        with self._lock:
            out = [self.put(e["resource"], flush=False) for e in bundle.get("entry", [])]
            self.flush()
            return out

    def get(self, resource_type: str, rid: str) -> dict | None:
        with self._lock:
            versions = self._versions.get((resource_type, rid))
            return copy.deepcopy(versions[-1]) if versions else None

    def history(self, resource_type: str, rid: str) -> list[dict]:
        with self._lock:
            return copy.deepcopy(self._versions.get((resource_type, rid), []))

    def search(self, resource_type: str, **params: str) -> list[dict]:
        """Supported params: ``patient``, ``encounter`` (references), ``identifier`` (value)."""
        out = []
        with self._lock:
            snapshot = [(k, v[-1]) for k, v in self._versions.items()]
        for (rt, _), res in snapshot:
            if rt != resource_type:
                continue
            refs = _refs(res)
            if "patient" in params and params["patient"] not in refs:
                continue
            if "encounter" in params and params["encounter"] not in refs:
                continue
            if "identifier" in params and params["identifier"] not in {i.get("value") for i in res.get("identifier", [])}:
                continue
            out.append(copy.deepcopy(res))
        return out
