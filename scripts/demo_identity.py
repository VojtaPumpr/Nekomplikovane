"""Fictional identities for the demo dataset (documentation/demo_dataset.md).

Everything here is invented: names are combined at random from common Czech first names
and surnames, addresses from real municipalities and generic street names, birth numbers
(rodná čísla) are generated from the fictional birth date with a valid checksum. Any match
with a real person is a coincidence. Deterministic: the same seed gives the same people.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta

MALE_FIRST = [
    "Jan", "Jiří", "Petr", "Josef", "Pavel", "Jaroslav", "Martin", "Tomáš", "Miroslav", "František",
    "Zdeněk", "Václav", "Karel", "Milan", "Michal", "Vladimír", "Lukáš", "David", "Jakub", "Ladislav",
    "Stanislav", "Roman", "Antonín", "Ondřej", "Radek", "Marek", "Daniel", "Vojtěch", "Libor", "Bohumil",
    "Oldřich", "Rudolf", "Luboš", "Aleš", "Vlastimil", "Ivo", "Dušan", "Lubomír", "Jindřich", "Emil",
]
FEMALE_FIRST = [
    "Marie", "Jana", "Eva", "Hana", "Anna", "Lenka", "Kateřina", "Věra", "Lucie", "Alena",
    "Petra", "Jaroslava", "Ludmila", "Helena", "Martina", "Jitka", "Zdeňka", "Veronika", "Michaela", "Ivana",
    "Monika", "Vlasta", "Zuzana", "Jarmila", "Markéta", "Dagmar", "Libuše", "Božena", "Miroslava", "Drahomíra",
    "Blanka", "Olga", "Irena", "Milada", "Renata", "Simona", "Dana", "Romana", "Gabriela", "Šárka",
]
# (male, female) surname forms
SURNAMES = [
    ("Novák", "Nováková"), ("Svoboda", "Svobodová"), ("Novotný", "Novotná"), ("Dvořák", "Dvořáková"),
    ("Černý", "Černá"), ("Procházka", "Procházková"), ("Kučera", "Kučerová"), ("Veselý", "Veselá"),
    ("Horák", "Horáková"), ("Němec", "Němcová"), ("Pokorný", "Pokorná"), ("Marek", "Marková"),
    ("Pospíšil", "Pospíšilová"), ("Hájek", "Hájková"), ("Jelínek", "Jelínková"), ("Král", "Králová"),
    ("Růžička", "Růžičková"), ("Beneš", "Benešová"), ("Fiala", "Fialová"), ("Sedláček", "Sedláčková"),
    ("Doležal", "Doležalová"), ("Zeman", "Zemanová"), ("Kolář", "Kolářová"), ("Navrátil", "Navrátilová"),
    ("Čermák", "Čermáková"), ("Vaněk", "Vaňková"), ("Urban", "Urbanová"), ("Blažek", "Blažková"),
    ("Kříž", "Křížová"), ("Kovář", "Kovářová"), ("Kratochvíl", "Kratochvílová"), ("Bartoš", "Bartošová"),
    ("Vlček", "Vlčková"), ("Polák", "Poláková"), ("Musil", "Musilová"), ("Kopecký", "Kopecká"),
    ("Šimek", "Šimková"), ("Konečný", "Konečná"), ("Malý", "Malá"), ("Holub", "Holubová"),
    ("Štěpánek", "Štěpánková"), ("Kadlec", "Kadlecová"), ("Matoušek", "Matoušková"), ("Staněk", "Staňková"),
    ("Říha", "Říhová"), ("Mareš", "Marešová"), ("Moravec", "Moravcová"), ("Tichý", "Tichá"),
    ("Valenta", "Valentová"), ("Šťastný", "Šťastná"), ("Lukáš", "Lukášová"), ("Bureš", "Burešová"),
    ("Hrubý", "Hrubá"), ("Sýkora", "Sýkorová"), ("Machala", "Machalová"), ("Skála", "Skálová"),
    ("Vávra", "Vávrová"), ("Tesař", "Tesařová"), ("Ševčík", "Ševčíková"), ("Mach", "Machová"),
    ("Zedník", "Zedníková"), ("Šebesta", "Šebestová"), ("Hladík", "Hladíková"), ("Pešek", "Pešková"),
    ("Odehnal", "Odehnalová"), ("Kunc", "Kuncová"), ("Bednář", "Bednářová"), ("Tvrdý", "Tvrdá"),
]
# (municipality, postal code) – South Moravia and Vysočina
TOWNS = [
    ("Brno", "602 00"), ("Brno", "612 00"), ("Brno", "615 00"), ("Brno", "616 00"), ("Brno", "621 00"),
    ("Brno", "625 00"), ("Brno", "628 00"), ("Brno", "635 00"), ("Blansko", "678 01"), ("Boskovice", "680 01"),
    ("Vyškov", "682 01"), ("Bučovice", "685 01"), ("Slavkov u Brna", "684 01"), ("Hodonín", "695 01"),
    ("Kyjov", "697 01"), ("Břeclav", "690 02"), ("Mikulov", "692 01"), ("Hustopeče", "693 01"),
    ("Znojmo", "669 02"), ("Ivančice", "664 91"), ("Rosice", "665 01"), ("Tišnov", "666 01"),
    ("Kuřim", "664 34"), ("Šlapanice", "664 51"), ("Židlochovice", "667 01"), ("Pohořelice", "691 23"),
    ("Moravský Krumlov", "672 01"), ("Třebíč", "674 01"), ("Velké Meziříčí", "594 01"), ("Žďár nad Sázavou", "591 01"),
    ("Jihlava", "586 01"), ("Letovice", "679 61"), ("Rousínov", "683 01"), ("Veselí nad Moravou", "698 01"),
]
STREETS = [
    "Nádražní", "Školní", "Hlavní", "Zahradní", "Komenského", "Masarykova", "Husova", "Palackého",
    "Smetanova", "Sokolská", "Lidická", "Jiráskova", "Polní", "Krátká", "Luční", "Tyršova", "Nová",
    "Družstevní", "Havlíčkova", "Pražská", "Vídeňská", "Úvoz", "Lesní", "Sadová", "Brněnská", "Riegrova",
]
# (code, name, weight)
INSURERS = [("111", "VZP", 55), ("201", "VoZP", 6), ("205", "ČPZP", 12), ("207", "OZP", 9),
            ("209", "ZPŠ", 3), ("211", "ZPMV", 12), ("213", "RBP", 3)]

DEPARTMENTS = [
    # (name, share of cases, number of surgeons)
    ("Oddělení hepatopankreatobiliární chirurgie", 0.50, 5),
    ("Oddělení břišní chirurgie", 0.30, 4),
    ("Oddělení onkochirurgie", 0.20, 3),
]

ANCHOR = date(2020, 1, 6)  # parser anchor of D+0 (src/xml_parser/spec/dataset.json)


@dataclass(slots=True)
class Person:
    given: str
    family: str
    male: bool
    title: str = ""
    suffix: str = ""

    @property
    def full(self) -> str:
        """'MUDr. Jan Novák, Ph.D.'"""
        core = f"{self.title} {self.given} {self.family}".strip()
        return f"{core}, {self.suffix}" if self.suffix else core

    @property
    def after_mudr(self) -> str:
        """Text to append after an existing 'MUDr.' placeholder."""
        rest = f"{self.given} {self.family}"
        return f"{rest}, {self.suffix}" if self.suffix else rest


@dataclass(slots=True)
class Staff:
    departments: dict[str, dict] = field(default_factory=dict)  # name -> {head, deputy, surgeons}
    anesthesiologists: list[Person] = field(default_factory=list)
    radiologists: list[Person] = field(default_factory=list)
    oncologists: list[Person] = field(default_factory=list)
    gastroenterologists: list[Person] = field(default_factory=list)
    nurses: list[Person] = field(default_factory=list)
    anesthesia_nurses: list[Person] = field(default_factory=list)
    gps: list[Person] = field(default_factory=list)

    def rows(self) -> list[dict]:
        out = []
        for dep, d in self.departments.items():
            out.append({"role": "přednosta / vedoucí lékař", "department": dep, "name": d["head"].full})
            out.append({"role": "zástupce přednosty", "department": dep, "name": d["deputy"].full})
            out += [{"role": "chirurg (operatér)", "department": dep, "name": p.full}
                    for p in d["surgeons"] if p is not d["head"] and p is not d["deputy"]]
        for role, people in (("anesteziolog", self.anesthesiologists), ("radiolog", self.radiologists),
                             ("onkolog", self.oncologists), ("gastroenterolog", self.gastroenterologists),
                             ("sestra", self.nurses), ("anesteziologická sestra", self.anesthesia_nurses),
                             ("praktický lékař", self.gps)):
            out += [{"role": role, "department": "", "name": p.full} for p in people]
        return out


class NameFactory:
    """Unique names across the whole demo (patients and staff never share a full name)."""

    def __init__(self, rng: random.Random):
        self.rng = rng
        self.used: set[tuple[str, str]] = set()

    def person(self, male: bool | None = None, title: str = "", suffix: str = "") -> Person:
        for _ in range(10_000):
            m = self.rng.random() < 0.5 if male is None else male
            given = self.rng.choice(MALE_FIRST if m else FEMALE_FIRST)
            family = self.rng.choice(SURNAMES)[0 if m else 1]
            if (given, family) not in self.used:
                self.used.add((given, family))
                return Person(given, family, m, title, suffix)
        raise RuntimeError("name pool exhausted")


def make_staff(names: NameFactory) -> Staff:
    rng = names.rng
    st = Staff()
    for dep, _, n_surgeons in DEPARTMENTS:
        head = names.person(title=rng.choice(["prof. MUDr.", "doc. MUDr."]), suffix=rng.choice(["CSc.", "Ph.D."]))
        deputy = names.person(title="MUDr.", suffix="Ph.D.")
        surgeons = [names.person(title="MUDr.", suffix=rng.choice(["", "", "Ph.D."])) for _ in range(n_surgeons)]
        st.departments[dep] = {"head": head, "deputy": deputy, "surgeons": [head, deputy] + surgeons}
    st.anesthesiologists = [names.person(title="MUDr.") for _ in range(6)]
    st.radiologists = [names.person(title="MUDr.") for _ in range(5)]
    st.oncologists = [names.person(title="MUDr.") for _ in range(3)]
    st.gastroenterologists = [names.person(title="MUDr.") for _ in range(3)]
    st.nurses = [names.person(male=rng.random() < 0.1, title="Bc." if rng.random() < 0.6 else "") for _ in range(10)]
    st.anesthesia_nurses = [names.person(male=rng.random() < 0.15, title="Bc." if rng.random() < 0.6 else "") for _ in range(5)]
    st.gps = [names.person(title="MUDr.") for _ in range(40)]
    return st


def birth_number(birth: date, male: bool, rng: random.Random) -> str:
    """Czech rodné číslo: YYMMDD/XXXX (mod 11) from 1954, YYMMDD/XXX before (no checksum)."""
    mm = birth.month + (0 if male else 50)
    prefix = f"{birth.year % 100:02d}{mm:02d}{birth.day:02d}"
    if birth.year < 1954:
        return f"{prefix}/{rng.randint(0, 999):03d}"
    while True:
        serial = rng.randint(0, 999)
        nine = int(prefix + f"{serial:03d}")
        check = nine % 11
        if check == 10:  # historical rule: remainder 10 -> check digit 0
            check = 0
        return f"{prefix}/{serial:03d}{check}"


def birth_number_valid(rc: str) -> bool:
    digits = rc.replace("/", "")
    if len(digits) == 9:
        return True
    if len(digits) != 10 or not digits.isdigit():
        return False
    nine, check = int(digits[:9]), int(digits[9])
    r = nine % 11
    return (r if r < 10 else 0) == check


def random_weekday(rng: random.Random, start: date, end: date) -> date:
    while True:
        d = start + timedelta(days=rng.randint(0, (end - start).days))
        if d.weekday() < 5:
            return d


def birth_date_for_age(rng: random.Random, op_day: date, age: int) -> date:
    """A birth date such that the patient is exactly ``age`` years old on ``op_day``."""
    latest = date(op_day.year - age, op_day.month, min(op_day.day, 28))
    return latest - timedelta(days=rng.randint(0, 364))


def phone(rng: random.Random) -> str:
    return f"+420 {rng.choice(['6', '7'])}{rng.randint(0, 99):02d} {rng.randint(0, 999):03d} {rng.randint(0, 999):03d}"


def address(rng: random.Random) -> dict:
    town, psc = rng.choice(TOWNS)
    return {"line": f"{rng.choice(STREETS)} {rng.randint(1, 120)}", "city": town, "postalCode": psc, "country": "CZ"}


def insurer(rng: random.Random) -> tuple[str, str]:
    codes = [(c, n) for c, n, _ in INSURERS]
    weights = [w for _, _, w in INSURERS]
    return rng.choices(codes, weights=weights)[0]


def department(rng: random.Random) -> str:
    return rng.choices([d for d, _, _ in DEPARTMENTS], weights=[w for _, w, _ in DEPARTMENTS])[0]
