"""Apply the fictional identities of dataset_demo/ to the FHIR bundles built from it.

    python scripts/enrich_demo_fhir.py [--fhir out-demo/fhir] [--identities dataset_demo/identities.csv]

The parser maps only what is in the XML: Patient without name/sex/birth date and all times
anchored at D+0 = 2020-01-06. This step (run after ``xml_parser build --dataset dataset_demo``)
edits the bundles in place:

* Patient: name, sex, birth date, rodné číslo, address, phone, GP, date of death,
  tag ``synthetic-identity`` (the person is invented),
* every absolute date/time is moved so that D+0 = ``datum_operace`` of the case
  (relative times D±N in extensions stay unchanged),
* Encounter: ``serviceProvider`` = department, participants (attending, head, deputy),
* Procedure (operations): performers (operator, assistants, anesthesiologist),
* Practitioner resources of the team are added to the case bundle (bundles stay
  self-contained for ``xml_parser validate``); all of them are also written to
  ``<fhir>/../practitioners/practitioners.json``, which ``make load-demo`` loads first, so the
  parallel load of case bundles only updates Practitioners that already exist.

Idempotent only on fresh parser output: run ``make build-demo`` (build + enrich) instead of
running this twice. See documentation/demo_dataset.md.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PARSER_ANCHOR = date(2020, 1, 6)
BASE = "https://mezi-radky.duckdns.org/fhir"
RC_SYSTEM = "https://mezi-radky.duckdns.org/fhir/sid/rodne-cislo"  # same as backend/app/services/clinical.py
TAG_SYSTEM = "https://mezi-radky.duckdns.org/fhir/CodeSystem/data-origin"
MARK = "https://mezi-radky.duckdns.org/fhir/StructureDefinition/demo-enriched"

TEAM_KEYS = ("operater", "asistent_1", "asistent_2", "anesteziolog", "osetrujici_lekar", "vedouci_lekar",
             "zastupce_prednosty", "prakticky_lekar")
_DATE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})(T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})?)?$")
_TITLE_RE = re.compile(r"^((?:prof\.|doc\.)?\s*MUDr\.|Bc\.|Mgr\.)\s+")


def _slug(text: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def practitioner_id(full_name: str) -> str:
    return "prac-" + hashlib.sha1(full_name.encode("utf-8")).hexdigest()[:12]


def practitioner(full_name: str) -> dict:
    """Practitioner from 'prof. MUDr. Jana Nováková, Ph.D.'."""
    core, _, suffix = full_name.partition(", ")
    m = _TITLE_RE.match(core)
    prefix = m.group(1).split() if m else []
    rest = core[m.end():] if m else core
    given, _, family = rest.partition(" ")
    name = {"text": full_name, "family": family, "given": [given]}
    if prefix:
        name["prefix"] = prefix
    if suffix:
        name["suffix"] = [suffix]
    return {
        "resourceType": "Practitioner",
        "id": practitioner_id(full_name),
        "meta": {"tag": [{"system": TAG_SYSTEM, "code": "synthetic-identity", "display": "smyšlená osoba (demo)"}]},
        "name": [name],
    }


def _ref(full_name: str) -> dict:
    return {"reference": f"Practitioner/{practitioner_id(full_name)}", "display": full_name}


def shift_dates(node, days: int):
    """Move every ISO date/dateTime string by ``days`` (D±N strings do not match)."""
    if isinstance(node, dict):
        return {k: shift_dates(v, days) for k, v in node.items()}
    if isinstance(node, list):
        return [shift_dates(v, days) for v in node]
    if isinstance(node, str):
        m = _DATE_RE.match(node)
        if m:
            if m.group(2):
                try:
                    return (datetime.fromisoformat(node.replace("Z", "+00:00")) + timedelta(days=days)).isoformat()
                except ValueError:
                    return node
            return (date.fromisoformat(m.group(1)) + timedelta(days=days)).isoformat()
    return node


def enrich_bundle(bundle: dict, ident: dict) -> dict:
    op_day = date.fromisoformat(ident["datum_operace"])
    bundle = shift_dates(bundle, (op_day - PARSER_ANCHOR).days)
    team = {
        "operater": ident["operater"], "asistent_1": ident["asistent_1"], "asistent_2": ident["asistent_2"],
        "anesteziolog": ident["anesteziolog"], "osetrujici_lekar": ident["osetrujici_lekar"],
        "vedouci_lekar": ident["vedouci_lekar"], "zastupce_prednosty": ident["zastupce_prednosty"],
        "prakticky_lekar": ident["prakticky_lekar"],
    }
    surgeries = []
    for entry in bundle["entry"]:
        r = entry["resource"]
        rt = r["resourceType"]
        if rt == "Patient":
            r["meta"] = {**r.get("meta", {}), "tag": [{"system": TAG_SYSTEM, "code": "synthetic-identity",
                                                        "display": "smyšlená osoba (demo)"}]}
            r.setdefault("identifier", []).append({"system": RC_SYSTEM, "value": ident["rodne_cislo"]})
            r["name"] = [{"use": "official", "text": f"{ident['jmeno']} {ident['prijmeni']}",
                          "family": ident["prijmeni"], "given": [ident["jmeno"]]}]
            r["gender"] = "male" if ident["pohlavi"] == "muž" else "female"
            r["birthDate"] = ident["datum_narozeni"]
            r["telecom"] = [{"system": "phone", "value": ident["telefon"], "use": "home"}]
            r["address"] = [{"use": "home", "line": [ident["ulice"]], "city": ident["obec"],
                             "postalCode": ident["psc"], "country": "CZ"}]
            r["generalPractitioner"] = [_ref(ident["prakticky_lekar"])]
            if ident["den_umrti"] != "":
                r["deceasedDateTime"] = (op_day + timedelta(days=int(ident["den_umrti"]))).isoformat()
            r.setdefault("extension", []).append({"url": MARK, "extension": [
                {"url": "insurer", "valueString": f"{ident['pojistovna_kod']} {ident['pojistovna']}"},
                {"url": "medicalRecordNumber", "valueString": ident["cislo_chorobopisu"]},
            ]})
        elif rt == "Encounter":
            r["serviceProvider"] = {"display": ident["oddeleni"]}
            r["participant"] = [
                {"type": [{"text": "ošetřující lékař"}], "individual": _ref(team["osetrujici_lekar"])},
                {"type": [{"text": "vedoucí lékař"}], "individual": _ref(team["vedouci_lekar"])},
                {"type": [{"text": "zástupce přednosty"}], "individual": _ref(team["zastupce_prednosty"])},
            ]
        elif rt == "Procedure" and r["id"].startswith("proc-surg"):
            surgeries.append(r)
    surgeries.sort(key=lambda p: (p.get("performedPeriod") or {}).get("start") or "")
    for i, p in enumerate(surgeries):
        if i == 0:
            p["performer"] = [
                {"function": {"text": "operatér"}, "actor": _ref(team["operater"])},
                {"function": {"text": "1. asistent"}, "actor": _ref(team["asistent_1"])},
                {"function": {"text": "2. asistent"}, "actor": _ref(team["asistent_2"])},
                {"function": {"text": "anesteziolog"}, "actor": _ref(team["anesteziolog"])},
            ]
    existing = {(e["resource"]["resourceType"], e["resource"]["id"]) for e in bundle["entry"]}
    for prac in map(practitioner, sorted(set(team.values()))):
        if ("Practitioner", prac["id"]) not in existing:
            bundle["entry"].append({"fullUrl": f"{BASE}/Practitioner/{prac['id']}", "resource": prac,
                                    "request": {"method": "PUT", "url": f"Practitioner/{prac['id']}"}})
    return bundle


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fhir", default=str(REPO / "out-demo" / "fhir"))
    ap.add_argument("--identities", default=str(REPO / "dataset_demo" / "identities.csv"))
    args = ap.parse_args(argv)
    with open(args.identities, encoding="utf-8") as fh:
        idents = {r["case_id"]: r for r in csv.DictReader(fh, delimiter=";")}
    fhir = Path(args.fhir)
    files = sorted(p for p in fhir.glob("*.json") if p.name != "index.json")
    done = 0
    with open(fhir / "all.ndjson", "w", encoding="utf-8") as all_fh:
        for path in files:
            bundle = json.loads(path.read_text(encoding="utf-8"))
            patient = next(e["resource"] for e in bundle["entry"] if e["resource"]["resourceType"] == "Patient")
            if any(i.get("system") == RC_SYSTEM for i in patient.get("identifier", [])):
                print(f"STOP: {path.name} už je obohacený – spusť znovu `make build-demo`.", file=sys.stderr)
                return 2
            ident = idents.get(path.stem)
            if ident is None:
                print(f"varování: {path.stem} nemá identitu v identities.csv – přeskakuji", file=sys.stderr)
            else:
                bundle = enrich_bundle(bundle, ident)
                done += 1
            path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            all_fh.write(json.dumps(bundle, ensure_ascii=False, separators=(",", ":")) + "\n")
    names = sorted({row[k] for row in idents.values() for k in TEAM_KEYS})
    prac_dir = fhir.parent / "practitioners"
    prac_dir.mkdir(parents=True, exist_ok=True)
    prac_bundle = {"resourceType": "Bundle", "id": "bundle-demo-practitioners", "type": "transaction", "entry": [
        {"fullUrl": f"{BASE}/Practitioner/{p['id']}", "resource": p, "request": {"method": "PUT", "url": f"Practitioner/{p['id']}"}}
        for p in map(practitioner, names)
    ]}
    (prac_dir / "practitioners.json").write_text(json.dumps(prac_bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Obohaceno {done} bundlů v {fhir}; {len(names)} lékařů v {prac_dir / 'practitioners.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
