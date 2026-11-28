"""Smaže všechny pacienty a jejich klinická data; uživatelské účty ponechá.

    python scripts/reset_patients.py [--yes] [--dry-run]

Backend se vybírá podle ``STORAGE_BACKEND`` (``memory`` | ``iris``):

* ``memory`` – smaže ``data/store/fhir.json`` (pacienti, dokumenty, analýzy)
  a obsah ``data/imports/``; v ``app.json`` vyprázdní jen tabulky navázané na
  pacienty (oblíbení, úlohy, výsledky, importy, revize). Uživatelé zůstanou.
* ``iris`` – přes FHIR REST smaže všechny FHIR resources a v ``app.Store``
  vyprázdní stejné tabulky. Účty zůstanou.

Před během musí být backend zastavený, aby memory store nepřepsal změny ze své
paměti; ``make reset-patients`` to zařídí.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "backend"), str(REPO / "src")]

#: Tabulky v app store, které patří k pacientům (uživatelé zůstávají).
DEPENDENT_TABLES = ("favorites", "jobs", "results", "imports", "reviews", "extra")


def _write_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def reset_memory(dry_run: bool) -> None:
    from storage.factory import data_dir

    root = data_dir()
    store = root / "store"
    fhir_path = store / "fhir.json"
    app_path = store / "app.json"

    if fhir_path.exists():
        resources = json.loads(fhir_path.read_text(encoding="utf-8"))
        patients = sum(1 for key in resources if key.startswith("Patient/"))
        print(f"FHIR store: {patients} pacientů, {len(resources)} resources")
        if not dry_run:
            fhir_path.unlink()
    else:
        print(f"FHIR store: {fhir_path} neexistuje")

    imports = root / "imports"
    if imports.is_dir():
        count = sum(1 for _ in imports.iterdir())
        print(f"Importy: {count} položek v {imports}")
        if not dry_run:
            shutil.rmtree(imports, ignore_errors=True)
            imports.mkdir(parents=True, exist_ok=True)

    if app_path.exists():
        data = json.loads(app_path.read_text(encoding="utf-8"))
        stripped = {name: len(data.get(name) or {}) for name in DEPENDENT_TABLES}
        users = len(data.get("users") or {})
        detail = ", ".join(f"{name}={count}" for name, count in stripped.items() if count)
        print(f"App store: {users} uživatelů zůstává" + (f"; smazáno: {detail}" if detail else ""))
        if not dry_run:
            for name in DEPENDENT_TABLES:
                data[name] = {}
            _write_json(app_path, data)
    else:
        print(f"App store: {app_path} neexistuje")


def _resource_types(base_url: str, client) -> list[str]:
    """Resource types, které FHIR server umí prohledávat (z CapabilityStatement)."""
    meta = client.get(f"{base_url}/metadata")
    meta.raise_for_status()
    types: list[str] = []
    for rest in meta.json().get("rest", []):
        for resource in rest.get("resource", []):
            interactions = {i.get("code") for i in resource.get("interaction", [])}
            if "search-type" in interactions:
                types.append(resource["type"])
    return types


def _ids(base_url: str, resource_type: str, client) -> list[str]:
    """Všechny ID daného typu (stránkování přes FHIR ``next`` odkazy)."""
    url: str | None = f"{base_url}/{resource_type}"
    params: dict[str, str] | None = {"_count": "500", "_elements": "id"}
    ids: list[str] = []
    while url:
        response = client.get(url, params=params)
        if response.status_code == 400 and params and "_elements" in params:
            params = {"_count": "500"}  # server nepodporuje _elements
            continue
        response.raise_for_status()
        data = response.json()
        for entry in data.get("entry", []):
            resource = entry.get("resource") or {}
            if resource.get("resourceType") == resource_type and resource.get("id"):
                ids.append(resource["id"])
        url = next((link["url"] for link in data.get("link", []) if link.get("relation") == "next"), None)
        params = None
    return ids


def reset_iris(dry_run: bool) -> None:
    import httpx

    from storage.factory import make_app_repository
    from storage.iris.connection import iris_settings

    app = make_app_repository()
    stripped = {name: len(app.t.get(name) or {}) for name in DEPENDENT_TABLES}
    users = len(app.t.get("users") or {})
    detail = ", ".join(f"{name}={count}" for name, count in stripped.items() if count)
    print(f"App store: {users} uživatelů zůstává" + (f"; smazáno: {detail}" if detail else ""))
    if not dry_run:
        for name in DEPENDENT_TABLES:
            app.t[name] = {}
        app._flush()

    settings = iris_settings()
    base = settings["fhir_url"].rstrip("/")
    with httpx.Client(auth=(settings["user"], settings["password"]), timeout=60.0) as client:
        try:
            types = _resource_types(base, client)
        except Exception as exc:
            print(f"FHIR: nepodařilo se načíst {base}/metadata: {exc}")
            raise SystemExit(1) from exc

        # Pacienti až nakonec (děti před rodiči).
        types.sort(key=lambda name: (name == "Patient", name))
        total = 0
        errors = 0
        for resource_type in types:
            ids = _ids(base, resource_type, client)
            if not ids:
                continue
            print(f"FHIR {resource_type}: {len(ids)}")
            total += len(ids)
            if dry_run:
                continue
            with ThreadPoolExecutor(max_workers=8) as pool:
                futures = {
                    pool.submit(client.delete, f"{base}/{resource_type}/{rid}"): rid for rid in ids
                }
                for future in as_completed(futures):
                    response = future.result()
                    if response.status_code >= 400:
                        errors += 1
                        print(f"  CHYBA {resource_type}/{futures[future]}: HTTP {response.status_code}")
        print(f"FHIR: {total} resources" + (" (dry-run, nic nesmazáno)" if dry_run else f", chyb {errors}"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--yes", action="store_true", help="bez potvrzení")
    parser.add_argument("--dry-run", action="store_true", help="jen spočítat, nic nemazat")
    args = parser.parse_args()

    from app.settings import _load_dotenv

    _load_dotenv()
    backend = os.environ.get("STORAGE_BACKEND", "memory").lower()
    print(f"Backend: {backend}")

    if not args.yes:
        answer = input("Smaže se vše o pacientech (účty zůstanou). Pokračovat? [y/N] ")
        if answer.strip().lower() != "y":
            print("Zrušeno.")
            return 1

    if backend == "iris":
        reset_iris(args.dry_run)
    else:
        reset_memory(args.dry_run)
    print("Hotovo." if not args.dry_run else "Dry-run: nic nebylo smazáno.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
