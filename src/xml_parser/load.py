"""Nahrání vygenerovaných transaction Bundle do FHIR serveru (IRIS)."""

from __future__ import annotations

import base64
import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class LoadResult:
    path: Path
    status: int
    entries: int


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


def load_bundle(
    path: Path,
    base_url: str,
    user: str,
    password: str,
    timeout: int = 600,
) -> LoadResult:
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
    return LoadResult(path=path, status=status, entries=entries)


def load_directory(
    directory: Path,
    base_url: str,
    user: str = "SuperUser",
    password: str = "SYS",
    timeout: int = 600,
) -> list[LoadResult]:
    if not directory.exists():
        raise FileNotFoundError(f"Adresář s bundly neexistuje: {directory}")
    files = sorted(path for path in directory.glob("*.json") if path.name != "index.json")
    if not files:
        raise FileNotFoundError(f"V adresáři nejsou žádné JSON bundly: {directory}")
    results: list[LoadResult] = []
    for path in files:
        results.append(load_bundle(path, base_url, user, password, timeout))
    return results
