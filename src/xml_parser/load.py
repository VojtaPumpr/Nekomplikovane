"""Nahrání vygenerovaných transaction Bundle do FHIR serveru (IRIS).

Nahrávání je paralelní a idempotentní: před uploadem se ověří, zda pacient z bundle
už na serveru existuje. Díky tomu lze přerušený ``make load`` spustit znovu a pokračuje
jen chybějícími případy; přenačtení všeho vynutí ``--force``.
"""

from __future__ import annotations

import base64
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

_HEAD_BYTES = 64 * 1024
_PATIENT_ID_RE = re.compile(r'"resourceType"\s*:\s*"Patient"\s*,\s*"id"\s*:\s*"([^"]+)"')


@dataclass(slots=True)
class LoadResult:
    path: Path
    status: int
    entries: int
    skipped: bool = False
    error: str | None = None
    seconds: float = 0.0


def _auth_header(user: str, password: str) -> str:
    raw = f"{user}:{password}".encode("utf-8")
    return "Basic " + base64.b64encode(raw).decode("ascii")


def _operation_outcome(body: bytes) -> str:
    try:
        value = json.loads(body.decode("utf-8"))
    except Exception:
        return body.decode("utf-8", errors="replace")[:2000]
    if value.get("resourceType") == "OperationOutcome":
        messages = []
        for issue in value.get("issue", []):
            severity = issue.get("severity", "?")
            text = (issue.get("details") or {}).get("text") or issue.get("diagnostics") or ""
            messages.append(f"{severity}: {text}")
        if messages:
            return "; ".join(messages)
    return json.dumps(value, ensure_ascii=False)[:2000]


def _patient_id(path: Path) -> str | None:
    """Patient ID z bundle (rychle z hlavičky souboru, fallback plný JSON)."""
    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            head = handle.read(_HEAD_BYTES)
    except OSError:
        return None
    match = _PATIENT_ID_RE.search(head)
    if match:
        return match.group(1)
    try:
        bundle = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    for entry in bundle.get("entry", []):
        resource = entry.get("resource") or {}
        if resource.get("resourceType") == "Patient" and resource.get("id"):
            return resource["id"]
    return None


def _exists(
    base_url: str,
    resource_type: str,
    rid: str,
    user: str,
    password: str,
    timeout: int = 30,
) -> bool:
    url = f"{base_url.rstrip('/')}/{resource_type}/{urllib.parse.quote(rid, safe='')}"
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/fhir+json", "Authorization": _auth_header(user, password)},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout):
            return True
    except urllib.error.HTTPError as exc:
        if exc.code in (404, 410):
            return False
        raise RuntimeError(f"{resource_type}/{rid}: HTTP {exc.code} – {_operation_outcome(exc.read())}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"nelze se připojit k {base_url}: {exc.reason}") from exc


def _already_loaded(path: Path, base_url: str, user: str, password: str, timeout: int) -> bool:
    patient_id = _patient_id(path)
    return bool(patient_id) and _exists(base_url, "Patient", patient_id, user, password, timeout)


def load_bundle(
    path: Path,
    base_url: str,
    user: str,
    password: str,
    timeout: int = 600,
) -> LoadResult:
    started = time.monotonic()
    with path.open("r", encoding="utf-8") as handle:
        bundle = json.load(handle)
    if not isinstance(bundle, dict) or bundle.get("resourceType") != "Bundle":
        raise ValueError(f"Soubor není FHIR Bundle: {path}")
    entries = len(bundle.get("entry", []))
    body = json.dumps(bundle, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    request = urllib.request.Request(
        base_url.rstrip("/") + "/",
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/fhir+json; charset=utf-8",
            "Accept": "application/fhir+json",
            "Prefer": "return=minimal",
            "Authorization": _auth_header(user, password),
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = response.status
            response.read()
    except urllib.error.HTTPError as exc:
        detail = _operation_outcome(exc.read())
        raise RuntimeError(f"{path.name}: HTTP {exc.code} – {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"{path.name}: nelze se připojit k {base_url}: {exc.reason}") from exc
    return LoadResult(path=path, status=status, entries=entries, seconds=time.monotonic() - started)


def load_directory(
    directory: Path,
    base_url: str,
    user: str = "SuperUser",
    password: str = "SYS",
    timeout: int = 600,
    workers: int = 8,
    force: bool = False,
    progress: Callable[[str], None] | None = None,
) -> list[LoadResult]:
    if not directory.exists():
        raise FileNotFoundError(f"Adresář s bundly neexistuje: {directory}")
    files = sorted(path for path in directory.glob("*.json") if path.name != "index.json")
    if not files:
        raise FileNotFoundError(f"V adresáři nejsou žádné JSON bundly: {directory}")

    workers = max(1, workers)
    total = len(files)
    skipped: set[Path] = set()
    if not force:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            existing = list(
                pool.map(lambda path: _already_loaded(path, base_url, user, password, timeout), files)
            )
        skipped = {path for path, loaded in zip(files, existing) if loaded}
        if skipped and progress:
            progress(
                f"Přeskočeno {len(skipped)}/{total} bundlů – případy už jsou v {base_url} "
                "(přenačtení: --force)."
            )

    results = [LoadResult(path=path, status=0, entries=0, skipped=True) for path in files if path in skipped]
    to_load = [path for path in files if path not in skipped]
    done = len(skipped)
    if to_load:
        pool = ThreadPoolExecutor(max_workers=workers)
        try:
            futures = {pool.submit(load_bundle, path, base_url, user, password, timeout): path for path in to_load}
            for future in as_completed(futures):
                path = futures[future]
                try:
                    result = future.result()
                except Exception as exc:  # jeden vadný bundle nesmí zahodit celý běh
                    result = LoadResult(path=path, status=0, entries=0, error=str(exc))
                results.append(result)
                done += 1
                if progress:
                    if result.error:
                        progress(f"[{done}/{total}] CHYBA {path.name}: {result.error}")
                    else:
                        progress(f"[{done}/{total}] {path.name}  {result.seconds:.1f} s")
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
    results.sort(key=lambda result: result.path.name)
    return results
