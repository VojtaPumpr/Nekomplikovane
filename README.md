# mezi_radky_hledej_drozdi

#HACKJAKBRNO, výzva 04

Bezztrátový parser XML datasetu do HL7 FHIR R4. Kód je v `src/xml_parser/`,
specifikace formátu a mapování v `src/xml_parser/spec/`.

## Co parser dělá

- Načte **všechny** atributy a všechny `Metadata/Item` včetně prázdných hodnot.
- Nic nenahrazuje fallbackem a nic klinického nedopočítává.
- `labels.csv` se vůbec nenačítá; výsledky (Clavien–Dindo) se doplní později.
- `PAC.Alergie` ukládá `Content` přesně jak je. Hodnota `neguje` se navíc
  namapuje na SNOMED CT `716186003` (No known allergy); text zůstává `neguje`.
- Neznámý `TypDokumentu` nebo `Item@Key` se zapíše do spec souboru jako
  `unmapped`. Parser pro něj nevytvoří náhradní resource.

## Příkazy

```bash
make parse     # XML -> out/canonical.jsonl
make build     # XML -> out/fhir/*.json, out/report.json, out/report.md
make validate  # strukturální validace out/fhir
make stats     # počty dokumentů a Itemů
make spec      # kontrola/aktualizace spec souborů
make test

make docker-up # IRIS for Health + FHIR server
make load      # nahrání out/fhir do http://localhost:52773/fhir/r4
make docker-down
```

Bez Makefile:

```bash
PYTHONPATH=src python3 -m xml_parser build --dataset dataset --out out
PYTHONPATH=src python3 -m xml_parser load --input out/fhir \
  --base-url http://localhost:52773/fhir/r4
```

## Výstup

```text
out/
├── canonical.jsonl       # raw model, bezztrátový
├── fhir/
│   ├── SYN-0001.json     # transaction Bundle na pacienta
│   ├── all.ndjson
│   └── index.json
├── report.json
└── report.md
```

Bundle používají `PUT`, takže opakované nahrání do FHIR serveru nevytvoří
duplicity.

## Docker

Konfigurace vychází z hackathon kitu a je v `docker/iris-fhir/`:

- `intersystems/irishealth-community:latest-cd`
- porty `1972` a `52773`
- namespace `FHIRSERVER`, endpoint `/fhir/r4`
- uživatel `SuperUser` / heslo `SYS`
- `merge.cpf` povoluje `%Service_CallIn`
- `out/fhir` je mountované do kontejneru pro nahrání

`start.sh` počká na IRIS a přes `irispython` vytvoří FHIR server. Data se
nahrávají až příkazem `make load`.

## Bez fallbacků

Výslovně se nedoplňuje:

- `DateTimeofDocument` se nenahrazuje `DateStart`,
- chybějící `MimeType` se nenahrazuje `text/plain`,
- žádné výchozí texty typu „Operace“, „Neuvedený lék“,
- žádné dopočítané BMI,
- žádná Dindo data z `labels.csv`,
- žádné LOINC/SNOMED kódy kromě explicitního `neguje`,
- text se nedělí na odstavce ani segmenty,
- obrácené `Period` se neprohazuje; do FHIR se neuloží a raw hodnoty zůstanou
  v extension.

Povinné strukturální minimum FHIR (`status`, `class`, `intent`) je explicitně
v `src/xml_parser/spec/fhir_defaults.json`.

Metadata-only dokumenty mají v `attachment.title` zdrojový `TypDokumentu`.
IRIS for Health odmítá zcela prázdný `Attachment`, a title je jediná
source-derived hodnota, která objekt zvalidní bez vymyšleného MIME typu nebo
dat.
