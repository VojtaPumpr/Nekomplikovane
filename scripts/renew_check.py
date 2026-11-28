"""Pomocné kontroly pro inkrementální `make renew_*`.

Příkazy:
    python scripts/renew_check.py fingerprint fixtures --split train
    python scripts/renew_check.py fingerprint build --split train
    python scripts/renew_check.py iris --split train

`iris` vypíše ``ok`` (v IRIS je přesně tento split), ``empty`` (žádná data),
``mixed`` (jiná data) nebo ``missing`` (FHIR neběží); exit code 0/1/2/3.
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DATASET = REPO / "dataset"
SPLITS = DATASET / "splits.csv"
LABELS = DATASET / "labels.csv"


def _cases(split: str) -> list[str]:
    with SPLITS.open(encoding="utf-8-sig", newline="") as handle:
        return sorted(
            row["pseudonym"].strip()
            for row in csv.DictReader(handle, delimiter=";")
            if (row.get("split") or "").strip() == split
        )


def _digest(paths, extra: str = "") -> str:
    digest = hashlib.sha256()
    digest.update(extra.encode())
    digest.update(b"\0")
    for path in sorted(Path(p) for p in paths):
        digest.update(path.relative_to(REPO).as_posix().encode())
        digest.update(b"\0")
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                digest.update(chunk)
        digest.update(b"\0")
    return digest.hexdigest()


def _xml_paths(cases: list[str]) -> list[Path]:
    return [DATASET / "synthetic" / f"{case}_documents_content.xml" for case in cases]


def fingerprint_fixtures(split: str) -> str:
    parts = [SPLITS, LABELS, REPO / "scripts" / "make_test_fixtures.py"]
    parts.extend(_xml_paths(_cases(split)))
    return _digest(parts, split)


def fingerprint_build(split: str) -> str:
    parser = REPO / "src" / "xml_parser"
    parts = [SPLITS, *sorted(p for p in parser.rglob("*") if p.is_file() and "__pycache__" not in p.parts)]
    parts.extend(_xml_paths(_cases(split)))
    return _digest(parts, split)


def _fhir_page(url: str, user: str, password: str) -> dict:
    request = urllib.request.Request(url, headers={"Accept": "application/fhir+json"})
    request.add_header("Authorization", "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode())
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)


def iris_status(split: str) -> tuple[str, int]:
    base = os.environ.get("IRIS_FHIR_URL", "http://localhost:52773/fhir/r4").rstrip("/")
    user = os.environ.get("IRIS_USER", "SuperUser")
    password = os.environ.get("IRIS_PASSWORD", "SYS")
    url = f"{base}/Patient?_elements=id&_count=1000"
    loaded: set[str] = set()
    try:
        for _ in range(50):  # IRIS vrací max. 100 položek na stránku
            payload = _fhir_page(url, user, password)
            for entry in payload.get("entry", []):
                resource_id = (entry.get("resource") or {}).get("id")
                if resource_id:
                    loaded.add(str(resource_id).upper())
            next_url = next(
                (link.get("url") for link in payload.get("link", []) if link.get("relation") == "next"),
                None,
            )
            if not next_url:
                break
            url = next_url
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError, ValueError):
        return "missing", 3
    target = {case.upper() for case in _cases(split)}
    if loaded == target:
        return "ok", 0
    if not loaded:
        return "empty", 1
    return "mixed", 2


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    fp = sub.add_parser("fingerprint")
    fp.add_argument("what", choices=["fixtures", "build"])
    fp.add_argument("--split", default="train")
    ir = sub.add_parser("iris")
    ir.add_argument("--split", default="train")
    args = ap.parse_args()

    if args.cmd == "fingerprint":
        value = fingerprint_fixtures(args.split) if args.what == "fixtures" else fingerprint_build(args.split)
        print(value)
        return 0

    status, code = iris_status(args.split)
    print(status)
    return code


if __name__ == "__main__":
    sys.exit(main())
