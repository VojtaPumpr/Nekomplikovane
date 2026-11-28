"""Demo dataset with fictional identities: dataset_demo/ next to dataset/ (never changes dataset/).

    python scripts/make_demo_dataset.py [--src dataset/synthetic] [--out dataset_demo] [--seed 2026]
                                        [--from 2022-01-01] [--to 2025-12-31]

For each anonymized case SYN-xxxx it invents a patient (name, sex and age consistent with
the documentation, birth date, rodné číslo, address, phone, health insurer, GP), a date of
the operation, a department and a team (operator, assistants, anesthesiologist, nurses,
attending physician, radiologists…) and fills them into the anonymization placeholders of
the XML ("SYN-0001 [ID]", "[žena, 58 let]", "MUDr.", "[ID]", "[ANON]") and replaces the
relative days D±N in document texts by calendar dates. Clinical text, D±N in XML attributes
and metadata (the parser builds all structured times from them) and the file names
(pseudonyms) stay unchanged, so the parser, the LLM pipeline and the case IDs keep working. Structured values for FHIR are written to
dataset_demo/identities.csv and applied by scripts/enrich_demo_fhir.py.

Deterministic: the same seed and input give the same output. See documentation/demo_dataset.md.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from demo_identity import (  # noqa: E402
    NameFactory,
    Person,
    address,
    birth_date_for_age,
    birth_number,
    department,
    insurer,
    make_staff,
    phone,
    random_weekday,
)

REPO = Path(__file__).resolve().parent.parent

IDENTITY_FIELDS = [
    "case_id", "prijmeni", "jmeno", "pohlavi", "datum_narozeni", "vek_pri_operaci", "rodne_cislo",
    "ulice", "obec", "psc", "telefon", "pojistovna_kod", "pojistovna", "cislo_chorobopisu",
    "prakticky_lekar", "datum_operace", "oddeleni", "operater", "asistent_1", "asistent_2",
    "anesteziolog", "osetrujici_lekar", "vedouci_lekar", "zastupce_prednosty", "den_umrti",
]

_DOC_RE = re.compile(r'(<Document TypDokumentu="([^"]+)"[^>]*>)(.*?)(</Document>)', re.S)
_HEADER_RE = re.compile(r"\[(muž|žena), (\d{1,3}) let\]")
_REL_DAY_RE = re.compile(r"(?<![A-Za-z0-9])D([+-]\d{1,3})(?!\d)(?:([ -])(\d{1,2}:\d{2}))?")
_CONTENT_RE = re.compile(r"(<Content>)(.*?)(</Content>)", re.S)
_EMPTY_MUDR = re.compile(r"MUDr\.(?![ \t]*[A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽa-záčďéěíňóřšťúůýž])")


def _fold(s: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def death_day(xml: str) -> int | None:
    """Day of death relative to the operation, from the discharge summary text (None = survived)."""
    t = _fold(xml)
    if "nemocny zemrel" not in t and "exitus letalis" not in t:
        return None
    m = re.search(r"d([+-]\d+)[^\n.]{0,80}exitus", t)
    if m:
        return int(m.group(1))
    m = re.search(r"hospitalizovan\w* od:\s*d[+-]?\d+\s+do:\s*d([+-]?\d+)", t)
    return int(m.group(1)) if m else None


class CaseIdentity:
    def __init__(self, case_id: str, xml: str, names: NameFactory, staff, rng: random.Random,
                 period: tuple[date, date]):
        m = _HEADER_RE.search(xml)
        male = (m.group(1) == "muž") if m else rng.random() < 0.5
        self.age = int(m.group(2)) if m else rng.randint(45, 80)
        self.case_id = case_id
        self.patient = names.person(male=male)
        self.op_day = random_weekday(rng, *period)
        self.birth = birth_date_for_age(rng, self.op_day, self.age)
        self.rc = birth_number(self.birth, male, rng)
        self.address = address(rng)
        self.phone = phone(rng)
        self.insurer = insurer(rng)
        self.chorobopis = f"{self.op_day.year % 100:02d}{rng.randint(10000, 99999)}"
        self.gp = rng.choice(staff.gps)
        self.department = department(rng)
        dep = staff.departments[self.department]
        surgeons = dep["surgeons"]
        # head and deputy operate more often
        weights = [3, 3] + [2] * (len(surgeons) - 2)
        self.operator = rng.choices(surgeons, weights=weights)[0]
        others = [s for s in surgeons if s is not self.operator]
        self.assistant1, self.assistant2 = rng.sample(others, 2)
        self.attending = rng.choice([s for s in others if s not in (dep["head"], dep["deputy"])] or others)
        self.head, self.deputy = dep["head"], dep["deputy"]
        self.anesthesiologist = rng.choice(staff.anesthesiologists)
        self.nurse1, self.nurse2 = rng.sample(staff.nurses, 2)
        self.anesthesia_nurse = rng.choice(staff.anesthesia_nurses)
        self.oncologist = rng.choice(staff.oncologists)
        self.gastroenterologist = rng.choice(staff.gastroenterologists)
        self.komise_radiologist = rng.choice(staff.radiologists)
        self.staff = staff
        self.rng = rng
        self.death_day = death_day(xml)

    @property
    def sex_label(self) -> str:
        return "muž" if self.patient.male else "žena"

    def row(self) -> dict:
        p = self.patient
        return {
            "case_id": self.case_id, "prijmeni": p.family, "jmeno": p.given, "pohlavi": self.sex_label,
            "datum_narozeni": self.birth.isoformat(), "vek_pri_operaci": self.age, "rodne_cislo": self.rc,
            "ulice": self.address["line"], "obec": self.address["city"], "psc": self.address["postalCode"],
            "telefon": self.phone, "pojistovna_kod": self.insurer[0], "pojistovna": self.insurer[1],
            "cislo_chorobopisu": self.chorobopis, "prakticky_lekar": self.gp.full,
            "datum_operace": self.op_day.isoformat(), "oddeleni": self.department, "operater": self.operator.full,
            "asistent_1": self.assistant1.full, "asistent_2": self.assistant2.full,
            "anesteziolog": self.anesthesiologist.full, "osetrujici_lekar": self.attending.full,
            "vedouci_lekar": self.head.full, "zastupce_prednosty": self.deputy.full,
            "den_umrti": "" if self.death_day is None else self.death_day,
        }

    # ------------------------------------------------------------------ text

    def _author(self, doc_type: str) -> Person:
        if doc_type.startswith("RIS."):
            return self.rng.choice(self.staff.radiologists)
        if doc_type.startswith("AMB.") or doc_type.startswith("OPE."):
            return self.operator
        if doc_type.startswith("LAB."):
            return self.attending
        return self.attending

    def fill_document(self, doc_type: str, body: str, ope_index: int) -> str:
        p = self.patient
        rng = self.rng
        # operation protocol header and team (a re-operation gets another surgeon of the department)
        if doc_type == "OPE.Protokol":
            if ope_index == 0:
                team = (self.operator, self.assistant1, self.assistant2)
            else:
                surgeons = self.staff.departments[self.department]["surgeons"]
                team = tuple(rng.sample(surgeons, 3))
            body = re.sub(r"(Operatér\s*:\s*)MUDr\.[ \t]*$", lambda m: m.group(1) + team[0].full, body, flags=re.M)
            body = re.sub(r"(1\. asistent\s*:\s*)MUDr\.[ \t]*$", lambda m: m.group(1) + team[1].full, body, flags=re.M)
            body = re.sub(r"(2\. asistent\s*:\s*)MUDr\.[ \t]*$", lambda m: m.group(1) + team[2].full, body, flags=re.M)
            body = re.sub(r"(Anesteziolog\s*:\s*)MUDr\.[ \t]*$", lambda m: m.group(1) + self.anesthesiologist.full,
                          body, flags=re.M)
            body = re.sub(r"(Sestra 1\s*:)[ \t]*$", lambda m: m.group(1) + " " + self.nurse1.full, body, flags=re.M)
            body = re.sub(r"(Sestra 2\s*:)[ \t]*$", lambda m: m.group(1) + " " + self.nurse2.full, body, flags=re.M)
            body = re.sub(r"(Anest\. sestra\s*:)[ \t]*$", lambda m: m.group(1) + " " + self.anesthesia_nurse.full,
                          body, flags=re.M)
        body = re.sub(r"(Příjmení a jméno pacienta\s*:\s*)SYN-\d{4} \[ID\]",
                      lambda m: m.group(1) + f"{p.family.upper()} {p.given}", body)
        body = re.sub(r"(Rodné číslo\s*:\s*)\[(?:muž|žena), \d{1,3} let\]", lambda m: m.group(1) + self.rc, body)
        body = re.sub(r"(Číslo chorobopisu\s*:\s*)\[ID\]", lambda m: m.group(1) + self.chorobopis, body)
        body = re.sub(
            r"(Pacient:\s+)SYN-\d{4} \(\[(?:muž|žena), (\d{1,3}) let\]\)(\s+Zdr\.poj\.:\s*)\[ANON\]",
            lambda m: f"{m.group(1)}{p.family.upper()} {p.given}, RČ {self.rc}, {m.group(2)} let"
                      f"{m.group(3)}{self.insurer[0]} ({self.insurer[1]})",
            body,
        )
        # signatures of the discharge summary / epicrisis
        body = re.sub(
            r"MUDr\.(\s+)MUDr\.(\s+)MUDr\.(\s*\n\s*zástupce přednosty\s+ved\. lékař\s+ošetřující lékař)",
            lambda m: f"{self.deputy.full}{m.group(1)}{self.head.full}{m.group(2)}{self.attending.full}{m.group(3)}",
            body,
        )
        body = body.replace(
            "Přítomni: chirurgie MUDr., onkologie MUDr., radiologie MUDr., gastroenterologie MUDr.",
            f"Přítomni: chirurgie {self.operator.full}, onkologie {self.oncologist.full}, "
            f"radiologie {self.komise_radiologist.full}, gastroenterologie {self.gastroenterologist.full}",
        )
        body = re.sub(r"(PL:\s*)MUDr\.(?=\s*(?:<|$))", lambda m: m.group(1) + self.gp.full, body, flags=re.M)
        body = re.sub(r'(<Item Key="LekarJmeno">)MUDr\.(</Item>)',
                      lambda m: m.group(1) + rng.choice(self.staff.radiologists).full + m.group(2), body)
        for key, digits in (("CisloZadanky", 9), ("CisloNalezu", 9), ("MetodaKod", 5), ("LekKod", 7)):
            body = re.sub(rf'(<Item Key="{key}">)\[ID\](</Item>)',
                          lambda m, d=digits: m.group(1) + f"{rng.randint(0, 10 ** d - 1):0{d}d}" + m.group(2), body)
        # any other empty "MUDr." = author of the document
        author = self._author(doc_type)
        body = _EMPTY_MUDR.sub(lambda m: author.full, body)
        return body

    def fill(self, xml: str) -> str:
        xml = xml.replace('<PatientDocuments rc="">', f'<PatientDocuments rc="{self.rc}">', 1)
        ope = {"n": 0}

        def doc(m: re.Match) -> str:
            doc_type = m.group(2)
            body = self.fill_document(doc_type, m.group(3), ope["n"])
            if doc_type == "OPE.Protokol":
                ope["n"] += 1
            return m.group(1) + body + m.group(4)

        xml = _DOC_RE.sub(doc, xml)
        # relative days in the document texts -> calendar dates (XML attributes and metadata
        # stay D±N: the parser and all structured relative times are built from them)
        return _CONTENT_RE.sub(lambda m: m.group(1) + self.dates_in_text(m.group(2)) + m.group(3), xml)

    def dates_in_text(self, text: str) -> str:
        def rep(m: re.Match) -> str:
            d = self.op_day + timedelta(days=int(m.group(1)))
            out = f"{d.day}. {d.month}. {d.year}"
            return f"{out} {m.group(3)}" if m.group(3) else out
        return _REL_DAY_RE.sub(rep, text)


LEFTOVER = [r"\[ID\]", r"\[ANON\]", r"\[(?:muž|žena), \d+ let\]", r"SYN-\d{4} ", _EMPTY_MUDR.pattern]
# relative days must not stay in document texts (checked only inside <Content>)
LEFTOVER_IN_TEXT = [_REL_DAY_RE.pattern]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--src", default=str(REPO / "dataset" / "synthetic"))
    ap.add_argument("--out", default=str(REPO / "dataset_demo"))
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--from", dest="date_from", default="2022-01-01")
    ap.add_argument("--to", dest="date_to", default="2025-12-31")
    args = ap.parse_args(argv)

    src, out = Path(args.src), Path(args.out)
    if out.resolve() == src.resolve() or (REPO / "dataset") in out.resolve().parents or out.resolve() == REPO / "dataset":
        print("STOP: výstup nesmí být v dataset/ (AGENTS.md pravidlo 5).", file=sys.stderr)
        return 2
    files = sorted(src.glob("SYN-*_documents_content.xml"))
    if not files:
        print(f"Žádná XML v {src}", file=sys.stderr)
        return 1
    period = (date.fromisoformat(args.date_from), date.fromisoformat(args.date_to))
    names = NameFactory(random.Random(f"{args.seed}:names"))
    staff = make_staff(names)

    xml_out = out / "synthetic"
    xml_out.mkdir(parents=True, exist_ok=True)
    rows, leftovers = [], {}
    for f in files:
        case_id = f.name.split("_")[0]
        xml = f.read_text(encoding="utf-8")
        ident = CaseIdentity(case_id, xml, names, staff, random.Random(f"{args.seed}:{case_id}"), period)
        new = ident.fill(xml)
        texts = "\n".join(m.group(2) for m in _CONTENT_RE.finditer(new))
        for pat in LEFTOVER + LEFTOVER_IN_TEXT:
            k = len(re.findall(pat, texts if pat in LEFTOVER_IN_TEXT else new))
            if k:
                leftovers[pat] = leftovers.get(pat, 0) + k
        (xml_out / f.name).write_text(new, encoding="utf-8")
        rows.append(ident.row())

    with open(out / "identities.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=IDENTITY_FIELDS, delimiter=";")
        w.writeheader()
        w.writerows(rows)
    with open(out / "staff.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["role", "department", "name"], delimiter=";")
        w.writeheader()
        w.writerows(staff.rows())
    meta = {
        "_synthetic": True,
        "description": "Demo dataset: anonymizované případy z dataset/synthetic doplněné o SMYŠLENÉ osobní údaje. "
                       "Nejsou to skuteční pacienti ani lékaři. Viz documentation/demo_dataset.md.",
        "source": str(src.relative_to(REPO) if src.is_relative_to(REPO) else src),
        "seed": args.seed,
        "period": [args.date_from, args.date_to],
        "cases": len(rows),
        "generator": "scripts/make_demo_dataset.py",
    }
    (out / "dataset_demo.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Hotovo: {len(rows)} případů → {xml_out}, identities.csv, staff.csv")
    if leftovers:
        print("Nenahrazené zástupné hodnoty:", leftovers)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
