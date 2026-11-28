# Demo dataset se smyšlenými identitami (`dataset_demo/`)

Pro ukázky aplikace potřebujeme pacienty, kteří vypadají jako skuteční – se jménem, rodným
číslem, adresou, skutečnými daty operací, odděleními a jmény lékařů. Původní dataset
(`dataset/synthetic/`, 500 případů `SYN-xxxx`) je anonymizovaný: místo jmen má `SYN-0001 [ID]`,
`MUDr.` bez jména, `[ID]`, `[ANON]`, věk a pohlaví jen jako `[žena, 58 let]` a časy relativně
`D±N` (dny od operace).

`dataset_demo/` je **kopie těchto 500 případů, do které jsou doplněné SMYŠLENÉ osobní údaje**.
Nejde o odanonymizaci – skutečné osoby za daty neexistují a nedají se zjistit. Všechna jména,
rodná čísla, adresy, telefony i lékaři jsou vymyšlené; případná shoda se skutečnou osobou je
náhodná.

## Rychlý postup

```
make demo-dataset     # dataset/synthetic → dataset_demo/   (jen když chcete data přegenerovat)
make build-demo       # dataset_demo/ → out-demo/fhir (parser) + doplnění identit do FHIR
make docker-up        # IRIS (pokud neběží)
make load-demo        # nahraje lékaře a 500 pacientů do IRIS
make up-iris          # aplikace nad IRIS, http://localhost:8080
make seed-doctor      # účty lekar/demo, vedeni/demo
```

`dataset_demo/` je v repozitáři už vygenerovaný, takže `make demo-dataset` není nutné spouštět.

**IRIS, ve které už jsou původní (anonymní) pacienti:** případy mají stejná ID (`syn-0001`…),
`make load-demo` je proto bez `FORCE` přeskočí. Pro nahrazení demo verzí:

```
make load-demo FORCE=1
```

FHIR server při tom vytvoří nové verze zdrojů (historie zůstává, nic se nemaže). Výsledky
analýz a review lékařů jsou vázané na ID hospitalizace a dokumentů, které se nemění, takže
zůstanou připojené. Citace v nich ale ukazují do textu, kam se doplnila jména – u dokumentů
s doplněným jménem před citovaným místem může zvýraznění citace sedět posunutě. Pro čisté
demo je lepší analýzy nad demo daty spustit znovu.

Když některý bundle při nahrávání selže (např. souběh zápisu do IRIS), stačí `make load-demo`
spustit znovu – už nahraní pacienti se přeskočí.

## Co se generuje

Skript `scripts/make_demo_dataset.py` (identity a jmenné seznamy v `scripts/demo_identity.py`):

| Údaj | Jak | Kde se objeví |
|---|---|---|
| Jméno a příjmení pacienta | náhodně z běžných českých jmen, **pohlaví podle dokumentace** (`[žena, 58 let]`), jména unikátní | hlavička operačního protokolu („SVOBODOVÁ Vlasta“), hlavička epikríz, FHIR `Patient.name` |
| Datum operace (D+0) | náhodný pracovní den **2022-01-01 – 2025-12-31** | všechna absolutní data ve FHIR (posun z kotvy parseru 2020-01-06); **v textech dokumentů místo `D±N` skutečná data** („EPIKRÍZA: 12. 9. 2023“, „Dne 2. 10. 2023 … exitus“) |
| Datum narození | aby věk v den operace **přesně odpovídal** věku z dokumentace | FHIR `Patient.birthDate` |
| Rodné číslo | z data narození, ženy měsíc + 50, od 1954 desetimístné s platným kontrolním součtem (dělitelné 11), před 1954 devítimístné | hlavičky dokumentů, atribut `rc` v XML, FHIR `Patient.identifier` |
| Adresa, telefon | obce Jihomoravského kraje a Vysočiny s PSČ, obecné názvy ulic; `+420 6xx/7xx …` | FHIR `Patient.address`, `Patient.telecom` |
| Zdravotní pojišťovna | 111 VZP, 201, 205, 207, 209, 211, 213 (váženě) | hlavička epikríz („Zdr.poj.: 111 (VZP)“), FHIR extension |
| Číslo chorobopisu, čísla žádanek/nálezů, kódy léků a metod | náhodná čísla | místo `[ID]` |
| Praktický lékař | jeden ze 40 smyšlených | „PL: MUDr. …“, FHIR `Patient.generalPractitioner` |
| Oddělení | 3 smyšlená oddělení: HPB chirurgie (50 %), břišní chirurgie (30 %), onkochirurgie (20 %) | FHIR `Encounter.serviceProvider` → **statistiky vedení mají řádek za každé oddělení** |
| Operační tým | operatér + 2 asistenti z oddělení (přednosta a zástupce operují častěji), anesteziolog, 2 sestry, anest. sestra; u reoperace jiný tým z oddělení | operační protokol, FHIR `Procedure.performer` (operatér, asistenti, anesteziolog) |
| Lékaři oddělení | přednosta / vedoucí lékař, zástupce přednosty, ošetřující lékař | podpisy epikríz, FHIR `Encounter.participant` |
| Ostatní | onkolog, radiolog, gastroenterolog (komise), radiologové (RTG/CT nálezy) | „Přítomni: …“, `LekarJmeno`, podpisy dokumentů |
| Datum úmrtí | jen u případů, kde dokumentace úmrtí uvádí (SYN-0008, SYN-0137) | FHIR `Patient.deceasedDateTime` |

Personál (90 smyšlených lékařů a sester, z toho 64 v operačních týmech a odděleních) je v `dataset_demo/staff.csv`, identity všech
pacientů v `dataset_demo/identities.csv` (oddělovač `;`, UTF-8).

## Co se nemění

- **Klinický text** – mění se jen řádky se zástupnými hodnotami a s daty (test to hlídá řádek po řádku).
- **Relativní časy `D±N` v atributech a metadatech XML** (`DateStart`, `DTPrijeti`, …) – parser
  z nich staví všechny strukturované časy (relativní den zůstává v extension
  `source-relative-datetime`, absolutní čas ve FHIR poli). V **textech** dokumentů jsou `D±N`
  nahrazené skutečnými daty.
- **Názvy souborů a ID případů** (`SYN-xxxx`) – zůstávají ID případu (`Encounter.identifier`),
  takže fungují fixtures analýz, splity a labely.
- **`dataset/`** se nemění (AGENTS.md pravidlo 5); skript odmítne zapisovat do `dataset/`.

## Jak to funguje

1. `scripts/make_demo_dataset.py` projde `dataset/synthetic/*.xml`. Pro každý případ vytvoří
   identitu (deterministicky z `--seed` a ID případu) a v XML nahradí zástupné hodnoty
   (`SYN-xxxx [ID]`, `[žena, 58 let]`, prázdné `MUDr.`, `[ID]`, `[ANON]`, prázdné sestry,
   `rc=""`). Prázdné `MUDr.` na konci dokumentu = autor podle typu dokumentu (radiolog u RIS,
   operatér u ambulantních záznamů a protokolů, jinak ošetřující lékař). Zapíše
   `dataset_demo/synthetic/*.xml`, `identities.csv`, `staff.csv`, `dataset_demo.json`
   (`_synthetic: true`). Na konci vypíše zástupné hodnoty, které nenahradil (dnes žádné).
2. `make build-demo` pustí parser (`xml_parser build --dataset dataset_demo --out out-demo`)
   a `scripts/enrich_demo_fhir.py`, který do bundlů doplní strukturované údaje (tabulka výše),
   posune všechna absolutní data na datum operace a přidá `Practitioner` zdroje (všichni
   lékaři i do `out-demo/practitioners/practitioners.json`). Pacient i lékaři mají
   `meta.tag` `synthetic-identity` („smyšlená osoba (demo)“).
3. `make load-demo` nahraje nejdřív lékaře, pak 500 bundlů (paralelně, `LOAD_WORKERS`).

Přegenerování s jinými lidmi nebo obdobím:

```
make demo-dataset DEMO_SEED=7 DEMO_FROM=2023-01-01 DEMO_TO=2025-06-30
make build-demo && make load-demo FORCE=1
```

## Ověření

```
cd backend && python -m pytest tests/unit/test_demo_dataset.py      # generátor + FHIR
python -m xml_parser validate --input out-demo/fhir                 # 0 error (PYTHONPATH=src)
curl -s -u SuperUser:SYS "http://localhost:52773/fhir/r4/Patient?_summary=count"   # 500
```

V aplikaci: `lekar` vidí pacienty se jmény, rodnými čísly a daty narození; `vedeni` vidí ve
Statistikách tři oddělení a roky 2022–2025.

## Skutečná data místo D±N v aplikacích

Interně se všechny časy dál počítají relativně k operaci (den 0) – časová osa, komplikace,
LLM modul i statistiky. Pro zobrazení posílá API **datum operace** (`op_date`, ISO datum dne
D+0, = datum příjmu − den příjmu) v `GET /patients/{id}/encounters`, `GET /encounters/{id}/timeline`
a `GET /encounters/{id}/medication`:

- **Webová aplikace:** `frontend/src/core/domain/days.ts` (`dayDate`, `dayText`, `relativeText`) a
  `frontend/src/hooks/dates.tsx` (`DayFormatProvider` v `EncounterSection` a `MedicationPage`,
  `useDayFormat()` v komponentách). Den komplikace, časová osa, sbalené úseky („… 5 dní bez
  komplikací (14. 3. 2025 až 18. 3. 2025)“), časy dokumentů a citací se ukazují jako data;
  relativní den („D+3 – 3. den po operaci“) je v tooltipu.
- **Mobilní aplikace:** `packaging/android/app/src/main/assets/www/app.js` – `dayLabel()` a
  `relText()` berou `op_date` z timeline.
- Bez `op_date` (starší server) se ukazuje původní `D±N`.
- Statistiky čtou z textu dny ve tvaru `D+20` i `2. 10. 2023` (`day_of` ve `stats/facts.py`).

U původního anonymního datasetu je D+0 kotva parseru (6. 1. 2020), takže data v aplikaci jsou
kolem ledna 2020; skutečná data dávají až demo data.

## Omezení

- **Statistiky podle lékařů:** operatér je ve FHIR `Procedure.performer`; ve Statistikách jde
  oddělení rozkliknout na operatéry, případně přepnout „Podle lékaře“
  (`documentation/statistiky_vedeni.md`).
- **Fixtures analýz** (`backend/tests/fixtures/llm*`) jsou psané pro anonymní texty s `D±N`;
  nad demo daty je nepoužívejte – analýzy spusťte skutečným LLM.
- Časové pásmo: posunutá data mají offset kotvy (`+01:00`) i v letním čase. Pro zobrazení data
  je to jedno, hodina může být o hodinu posunutá.
- Rodná čísla jsou formálně platná (datum + kontrolní součet), takže **mohou náhodně odpovídat
  rodnému číslu skutečné osoby**. Data jsou proto jen pro ukázky – nepoužívat mimo demo a
  nezveřejňovat jako skutečné záznamy. (Pravidlo AGENTS.md č. 7 – prefix 99 – platí dál pro
  `seed_demo.py` a testy; pro `dataset_demo/` je výjimka na přání týmu, viz DECISIONS.)
- Délka hospitalizace v `Encounter.period` má stejné omezení jako původní data (hlavička
  operace obsahuje jen první úsek pobytu, viz PROGRESS č. 15).
