"""Seed demo data: users, patients from export_pacienti, pre-computed analyses.

    python scripts/seed_demo.py [--keep]

Patient data and analyses are loaded from Claude outputs/export_pacienti/pacienti.json.
No LLM is needed; analyses are stored directly from the export.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "backend"), str(REPO / "src")]

from app.auth.security import hash_password  # noqa: E402
from cdc_harness.case import PSEUDONYM_SYSTEM, parse_xml  # noqa: E402
from cdc_harness.models import AnalysisResult  # noqa: E402

RC_SYSTEM = "https://mezi-radky.duckdns.org/fhir/sid/rodne-cislo"

EXPORT_PATH = REPO / "dataset" / "demo_pacienti.json"

USERS = [
    # id, login, display name, role, linked patient, env var with password
    ("u-doc1", "lekar", "MUDr. Tereza Malá", "doctor", None, "DEMO_PASSWORD_DOCTOR"),
    ("u-doc2", "lekar2", "MUDr. Ondřej Krátký", "doctor", None, "DEMO_PASSWORD_DOCTOR"),
    ("u-staff", "sestra", "Bc. Lucie Pokorná (personál)", "staff", None, "DEMO_PASSWORD_STAFF"),
    ("u-pat", "pacient", "Simona Valentová", "patient", "syn-0015", "DEMO_PASSWORD_PATIENT"),
    ("u-admin", "admin", "Administrátor", "admin", None, "DEMO_PASSWORD_ADMIN"),
    ("u-mgmt", "vedeni", "Vedení nemocnice", "management", None, "DEMO_PASSWORD_MANAGEMENT"),
]

_GENDER = {"muž": "male", "žena": "female"}


def _load_export() -> list[dict]:
    return json.loads(EXPORT_PATH.read_text(encoding="utf-8"))["pacienti"]


# (patient_id, name, gender, birth, rc, phone, [case_ids], analyse?) – built from export at runtime
def _patients_from_export(export: list[dict]) -> list[tuple]:
    out = []
    for p in export:
        pac = p["pacient"]
        pid = p["analyza"]["patient_id"].removeprefix("Patient/")
        name = pac["jmeno"]
        gender = _GENDER.get(pac["pohlavi"], "unknown")
        out.append((pid, name, gender, pac["datum_narozeni"], pac["rodne_cislo"],
                    pac["telefon"], [p["case_id"]], True))
    return out


CONSENTS = {
    "syn-0015": [("Souhlas s hospitalizací", "2024-03-31", "active"),
                 ("Informovaný souhlas s operačním výkonem", "2024-03-31", "active"),
                 ("Souhlas s anestezií", "2024-03-31", "active")],
    "syn-0063": [("Souhlas s hospitalizací", "2024-01-01", "active"),
                 ("Informovaný souhlas s operačním výkonem", "2024-01-01", "active")],
}


def _shift(ts: str | None, days: int) -> str | None:
    if not ts:
        return ts
    dt = datetime.fromisoformat(ts)
    return (dt + timedelta(days=days)).isoformat()


def demo_bundle(case_id: str, pid: str, shift_days: int = 0) -> dict:
    bundle = parse_xml(REPO / "dataset" / "synthetic" / f"{case_id}_documents_content.xml")
    old = next(e["resource"]["id"] for e in bundle["entry"] if e["resource"]["resourceType"] == "Patient")
    text = json.dumps(bundle, ensure_ascii=False).replace(f'"Patient/{old}"', f'"Patient/{pid}"')
    bundle = json.loads(text)
    bundle["entry"] = [e for e in bundle["entry"] if e["resource"]["resourceType"] != "Patient"]
    for e in bundle["entry"]:
        r = e["resource"]
        if r["resourceType"] == "Encounter":
            r.setdefault("identifier", []).append({"system": PSEUDONYM_SYSTEM, "value": case_id})
            if shift_days:  # previous hospitalization: shift only the displayed encounter period
                r["period"] = {k: _shift(v, shift_days) for k, v in (r.get("period") or {}).items()}
    return bundle


def seed_users(container, only: set[str] | None = None) -> None:
    """Demo accounts only (used when real patients come from IRIS FHIR)."""
    for uid, login, name, role, patient, env in USERS:
        if only and login not in only:
            continue
        container.app.add_user({"id": uid, "login": login, "display_name": name, "role": role, "patient_id": patient,
                                "password_hash": hash_password(os.environ.get(env, "demo"))})


def seed(container, run_analyses: bool = True, wait: bool = True) -> None:
    export = _load_export()
    analyses_by_case = {p["case_id"]: p["analyza"] for p in export}
    PATIENTS = _patients_from_export(export)

    seed_users(container)
    for pid, name, gender, birth, rc, phone, cases, analyse in PATIENTS:
        given, family = name.split(" ", 1)
        container.fhir.put({
            "resourceType": "Patient", "id": pid,
            "identifier": [{"system": RC_SYSTEM, "value": rc}],
            "name": [{"text": name, "given": [given], "family": family}],
            "gender": gender, "birthDate": birth, "telecom": [{"system": "phone", "value": phone}],
        })
        for i, cid in enumerate(cases):
            container.fhir.put_bundle(demo_bundle(cid, pid, shift_days=-420 * i))
        for j, (title, date, st) in enumerate(CONSENTS.get(pid, []), 1):
            container.fhir.put({"resourceType": "Consent", "id": f"{pid}-consent-{j}", "status": st,
                                "scope": {"text": "treatment"}, "category": [{"text": title}],
                                "patient": {"reference": f"Patient/{pid}"}, "dateTime": date})
    container.clinical.invalidate()
    container.app.add_favorite("u-doc1", "syn-0047")  # Rudolf Kopecký – grade IVa
    container.app.add_favorite("u-doc1", "syn-0063")  # David Čermák – grade II
    if not run_analyses:
        return
    for pid, *_, cases, analyse in PATIENTS:
        if not analyse:
            continue
        for cid in cases:
            if cid not in analyses_by_case:
                continue
            result = AnalysisResult.model_validate(analyses_by_case[cid])
            eid = result.encounter_id.removeprefix("Encounter/")
            container.jobs.store_result(eid, result)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true", help="do not delete existing data/store")
    ap.add_argument("--users-only", action="store_true", help="only demo accounts, no patients/analyses (IRIS FHIR holds the real ones)")
    ap.add_argument("--only-user", action="append", metavar="LOGIN",
                    help="with --users-only: seed only this login (repeatable), e.g. --only-user lekar")
    args = ap.parse_args()
    from app.settings import _load_dotenv

    _load_dotenv()
    from storage.factory import data_dir as _data_dir

    data_dir = _data_dir()
    if not args.keep and not args.users_only and os.environ.get("STORAGE_BACKEND", "memory") == "memory":
        shutil.rmtree(data_dir / "store", ignore_errors=True)
    from app.container import Container

    c = Container()
    if args.users_only:
        only = set(args.only_user or [])
        seed_users(c, only)
        count = sum(1 for u in USERS if not only or u[1] in only)
        print(f"Seed hotov: {count} uživatelů (pacienti se berou z FHIR/IRIS).")
        return
    export = _load_export()
    seed(c)
    n_patients = len(export)
    n_analyses = sum(1 for p in export if p.get("analyza"))
    print(f"Seed hotov: {n_patients} pacientů, {len(USERS)} uživatelů, {n_analyses} analýz.")
    if hasattr(c.fhir, "flush"):
        c.fhir.flush()


if __name__ == "__main__":
    main()
