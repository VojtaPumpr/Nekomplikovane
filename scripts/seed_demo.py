"""Seed demo data: users, FICTIONAL patients linked to dataset cases, analyses.

    python scripts/seed_demo.py [--real-llm] [--keep]

All personal data below are made up (birth numbers start with 99, i.e. they are not
valid existing ones). Case pseudonyms (SYN-xxxx) stay as case IDs. Without
``--real-llm`` the analyses come from the stored synthetic fixtures, so the demo works
without access to an LLM.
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

RC_SYSTEM = "https://mezi-radky.duckdns.org/fhir/sid/rodne-cislo"

USERS = [
    # id, login, display name, role, linked patient, env var with password
    ("u-doc1", "lekar", "MUDr. Tereza Malá", "doctor", None, "DEMO_PASSWORD_DOCTOR"),
    ("u-doc2", "lekar2", "MUDr. Ondřej Krátký", "doctor", None, "DEMO_PASSWORD_DOCTOR"),
    ("u-staff", "sestra", "Bc. Lucie Pokorná (personál)", "staff", None, "DEMO_PASSWORD_STAFF"),
    ("u-pat", "pacient", "Jana Nováková", "patient", "pat-01", "DEMO_PASSWORD_PATIENT"),
    ("u-admin", "admin", "Administrátor", "admin", None, "DEMO_PASSWORD_ADMIN"),
    ("u-mgmt", "vedeni", "Vedení nemocnice", "management", None, "DEMO_PASSWORD_MANAGEMENT"),
]

# id, name, gender, birth date, RČ (fictional, prefix 99), phone, [current case, previous cases...], analyse?
PATIENTS = [
    ("pat-01", "Jana Nováková", "female", "1966-03-14", "995314/0018", "+420 999 100 201", ["SYN-0001"], True),
    ("pat-02", "Petr Dvořák", "male", "1963-09-02", "990902/0027", "+420 999 100 202", ["SYN-0004", "SYN-0006"], True),
    ("pat-03", "Marie Svobodová", "female", "1958-11-23", "996123/0036", "+420 999 100 203", ["SYN-0012"], True),
    ("pat-04", "Josef Černý", "male", "1955-06-30", "990630/0045", "+420 999 100 204", ["SYN-0010"], True),
    ("pat-05", "Eva Procházková", "female", "1964-01-18", "995118/0054", "+420 999 100 205", ["SYN-0002"], True),
    ("pat-06", "Karel Veselý", "male", "1970-04-07", "990407/0063", "+420 999 100 206", ["SYN-0005"], False),
    ("pat-07", "Alena Horáková", "female", "1961-08-11", "995811/0072", "+420 999 100 207", ["SYN-0272"], True),
]

CONSENTS = {
    "pat-01": [("Souhlas s hospitalizací", "2020-01-03", "active"), ("Informovaný souhlas s operačním výkonem", "2020-01-03", "active"),
               ("Souhlas s anestezií", "2020-01-03", "active"), ("Souhlas s podáním transfuze", "2020-01-03", "rejected")],
    "pat-02": [("Souhlas s hospitalizací", "2020-01-01", "active"), ("Informovaný souhlas s operačním výkonem", "2020-01-01", "active")],
    "pat-04": [("Souhlas s hospitalizací", "2020-01-02", "active")],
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
    seed_users(container)
    for pid, name, gender, birth, rc, phone, cases, analyse in PATIENTS:
        given, family = name.split(" ", 1)
        container.fhir.put({
            "resourceType": "Patient", "id": pid, "meta": {"tag": [{"code": "demo-fictional"}]},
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
    container.app.add_favorite("u-doc1", "pat-01")
    container.app.add_favorite("u-doc1", "pat-04")
    if not run_analyses:
        return
    for pid, *_, cases, analyse in PATIENTS:
        if not analyse:
            continue
        for enc in container.clinical.encounters(pid):
            container.jobs.submit_analysis(enc["id"])
    if wait:
        container.jobs.wait(timeout=600)
        # the doctor already confirmed the complication of patient 1 (so the patient sees it)
        enc = container.clinical.encounters("pat-01")[0]["id"]
        active, _ = container.results.complications(enc, "doctor")
        user = container.app.get_user("u-doc1")
        for c in active:
            container.review.act(c.id, user, "confirm")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real-llm", action="store_true", help="analyses with the real LLM (needs LLM_API_KEY)")
    ap.add_argument("--keep", action="store_true", help="do not delete existing data/store")
    ap.add_argument("--users-only", action="store_true", help="only demo accounts, no patients/analyses (IRIS FHIR holds the real ones)")
    ap.add_argument("--only-user", action="append", metavar="LOGIN",
                    help="with --users-only: seed only this login (repeatable), e.g. --only-user lekar")
    args = ap.parse_args()
    from app.settings import _load_dotenv

    _load_dotenv()
    os.environ["LLM_MODE"] = "real" if args.real_llm else "fake"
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
    before = {j["id"] for j in c.app.list_jobs()}
    seed(c)
    jobs = [j for j in c.app.list_jobs() if j["id"] not in before]
    failed = [j for j in jobs if j["status"] == "failed"]
    print(f"Seed hotov: {len(PATIENTS)} pacientů, {len(USERS)} uživatelů, {len(jobs)} analýz ({len(failed)} selhalo).")
    for j in failed:
        print("  selhalo:", j["encounter_id"], j["error"])
    if hasattr(c.fhir, "flush"):
        c.fhir.flush()


if __name__ == "__main__":
    main()
