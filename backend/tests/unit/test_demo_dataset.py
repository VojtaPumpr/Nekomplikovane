"""Demo dataset with fictional identities (scripts/make_demo_dataset.py, scripts/enrich_demo_fhir.py)."""

import csv
import json
import random
import re
import sys
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts"))

import enrich_demo_fhir  # noqa: E402
import make_demo_dataset  # noqa: E402
from demo_identity import birth_date_for_age, birth_number, birth_number_valid  # noqa: E402

SRC = REPO / "dataset" / "synthetic"


def test_birth_number_checksum_and_sex():
    rng = random.Random(1)
    rc = birth_number(date(1966, 9, 18), male=False, rng=rng)
    assert re.fullmatch(r"\d{6}/\d{4}", rc) and rc.startswith("665918") and birth_number_valid(rc)
    assert birth_number(date(1970, 1, 5), male=True, rng=rng).startswith("700105")
    assert re.fullmatch(r"\d{6}/\d{3}", birth_number(date(1950, 3, 1), male=True, rng=rng))  # before 1954
    assert all(birth_number_valid(birth_number(date(1960 + i % 40, 1 + i % 12, 1 + i % 28), i % 2 == 0, rng))
               for i in range(500))


def test_birth_date_matches_age():
    rng = random.Random(2)
    op = date(2024, 3, 15)
    for age in (35, 58, 89):
        b = birth_date_for_age(rng, op, age)
        assert op.year - b.year - ((op.month, op.day) < (b.month, b.day)) == age


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    src = tmp_path_factory.mktemp("src")
    for case in ("SYN-0001", "SYN-0008"):
        (src / f"{case}_documents_content.xml").write_bytes((SRC / f"{case}_documents_content.xml").read_bytes())
    out = tmp_path_factory.mktemp("demo")
    assert make_demo_dataset.main(["--src", str(src), "--out", str(out)]) == 0
    return src, out


def test_generator_fills_all_placeholders_and_keeps_clinical_text(demo):
    src, out = demo
    for f in sorted((out / "synthetic").glob("*.xml")):
        new = f.read_text(encoding="utf-8")
        ET.fromstring(new.encode("utf-8"))  # still valid XML
        for pat in make_demo_dataset.LEFTOVER:
            assert not re.search(pat, new), (f.name, pat)
        texts = "".join(re.findall(r"<Content>(.*?)</Content>", new, re.S))
        assert not re.search(make_demo_dataset._REL_DAY_RE.pattern, texts)  # dates instead of D±N in texts
        assert 'DateStart="D' in new  # structured relative times for the parser stay
        old = (src / f.name).read_text(encoding="utf-8")
        assert len(old.splitlines()) == len(new.splitlines())
        # only placeholder lines changed
        for a, b in zip(old.splitlines(), new.splitlines()):
            if a != b:
                assert re.search(r"MUDr\.|\[ID\]|\[ANON\]|let\]|SYN-\d{4}|[Ss]estra|rc=\"\"|D[+-]\d", a), a


def test_identities_consistent_with_documentation(demo):
    _, out = demo
    rows = {r["case_id"]: r for r in csv.DictReader(open(out / "identities.csv", encoding="utf-8"), delimiter=";")}
    r = rows["SYN-0001"]
    assert (r["pohlavi"], r["vek_pri_operaci"]) == ("žena", "58")  # header "[žena, 58 let]"
    assert r["rodne_cislo"][2] in "56" and birth_number_valid(r["rodne_cislo"])  # women: month + 50
    assert "2022-01-01" <= r["datum_operace"] <= "2025-12-31"
    assert r["operater"] and r["oddeleni"] and r["den_umrti"] == ""
    assert rows["SYN-0008"]["den_umrti"] == "20"  # "exitus letalis" D+20
    xml = (out / "synthetic" / "SYN-0001_documents_content.xml").read_text(encoding="utf-8")
    assert f"Operatér    : {r['operater']}" in xml
    assert f'rc="{r["rodne_cislo"]}"' in xml
    op = date.fromisoformat(r["datum_operace"])
    assert f"{op.day}. {op.month}. {op.year}" in xml  # D+0 in texts -> operation date
    assert json.loads((out / "dataset_demo.json").read_text(encoding="utf-8"))["_synthetic"] is True


def test_generator_is_deterministic(demo, tmp_path):
    src, out = demo
    assert make_demo_dataset.main(["--src", str(src), "--out", str(tmp_path)]) == 0
    assert (tmp_path / "identities.csv").read_text(encoding="utf-8") == (out / "identities.csv").read_text(encoding="utf-8")


def test_generator_refuses_to_write_into_dataset(tmp_path):
    assert make_demo_dataset.main(["--src", str(SRC), "--out", str(REPO / "dataset" / "demo")]) == 2


def test_enrich_bundle(syn1_bundle, demo):
    _, out = demo
    ident = next(r for r in csv.DictReader(open(out / "identities.csv", encoding="utf-8"), delimiter=";")
                 if r["case_id"] == "SYN-0001")
    b = enrich_demo_fhir.enrich_bundle(json.loads(json.dumps(syn1_bundle)), ident)
    res = {e["resource"]["id"]: e["resource"] for e in b["entry"]}
    p = res["syn-0001"]
    assert p["name"][0]["family"] == ident["prijmeni"] and p["birthDate"] == ident["datum_narozeni"]
    assert p["gender"] == "female" and {"system": enrich_demo_fhir.RC_SYSTEM, "value": ident["rodne_cislo"]} in p["identifier"]
    assert p["meta"]["tag"][0]["code"] == "synthetic-identity"
    enc = res["enc-syn-0001"]
    assert enc["serviceProvider"]["display"] == ident["oddeleni"]
    surg = next(r for r in res.values() if r["id"].startswith("proc-surg"))
    assert surg["performedPeriod"]["start"].startswith(ident["datum_operace"])  # D+0 moved to the operation date
    assert surg["performer"][0]["actor"]["display"] == ident["operater"]
    assert surg["performer"][0]["actor"]["reference"] == f"Practitioner/{enrich_demo_fhir.practitioner_id(ident['operater'])}"
    assert res[enrich_demo_fhir.practitioner_id(ident["operater"])]["resourceType"] == "Practitioner"
    # relative times stay untouched
    assert json.dumps(b).count("D+0") == json.dumps(syn1_bundle).count("D+0")
