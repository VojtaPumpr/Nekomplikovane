# XML formát a spec parseru

Parser čte soubory `dataset/synthetic/SYN-XXXX_documents_content.xml`.
Pseudonym se bere z názvu souboru, nikoli z `labels.csv`.

## Struktura XML

```xml
<PatientDocuments rc="">
  <Operation op_start="D+0 09:30:00" op_end="D+0 15:05:00"
             window_start="D-6 08:00:00" window_end="D+30 15:05:00"
             DTPrijeti="D-6 08:00:00" DTPropusteni="D+15 12:00:00">
    <REDCap dg="C250"
            op_date_start="D+0" op_time_start="09:30"
            op_date_end="D+0" op_time_end="15:05"/>
    <Document TypDokumentu="AMB.Karta"
              Reason="date in window"
              DateStart="D-205 06:20:00"
              DateEnd="D-205 06:20:00">
      <Metadata>
        <Item Key="DTPosledni">D-1 23:00:00</Item>
        <Item Key="DTPrvni">D-205 11:22:00</Item>
        <Item Key="DateTimeofDocument"/>
      </Metadata>
      <Note>metadata only - no document attachment</Note>
      <Content/>
    </Document>
  </Operation>
</PatientDocuments>
```

- Všechny atributy se ukládají bez změny.
- Všechny `Metadata/Item` se ukládají v pořadí, včetně prázdné hodnoty.
- `Note` a `Content` se ukládají přesně, bez stripování a bez dělení.
- Neznámé atributy/elementy se ukládají jako raw metadata.

## Relativní časy

`D±N`, `D±N HH:MM:SS` i `D±NTHH:MM:SS` se převádějí na absolutní FHIR
`dateTime` podle anchoru v `src/xml_parser/spec/dataset.json`. Původní hodnota
je vždy v extension `source-relative-datetime`.

## Spec soubory

| Soubor | Význam |
|---|---|
| `spec/document_types.json` | všechny `TypDokumentu` a jejich FHIR resource |
| `spec/item_keys.json` | všechny `Metadata/Item@Key` a jejich cíle |
| `spec/fhir_defaults.json` | povinné strukturální minimum FHIR |
| `spec/icd10_map.json` | explicitní převod MKN-10 → WHO ICD-10 (jen uvedené kódy) |
| `spec/dataset.json` | anchor, timezone, base URL, verze |

`base_url` v `spec/dataset.json` je **kanonický namespace**, ne adresa živého
serveru – nikam se nevolá a nemusí být dohledatelný. Musí ale být pod doménou,
kterou projekt ovládá. Používá se `https://mezi-radky.duckdns.org/fhir` (DuckDNS,
na kterém běží nasazení); doména `mezi-radky.cz` patří cizímu subjektu
(knihkupectví v Plzni) a nesmí se používat.

### Přidání nového typu dokumentu

1. Parser při běhu zapíše neznámý typ do `spec/document_types.json`:

   ```json
   "NEW.Type": {
     "resources": [],
     "status": "unmapped",
     "first_seen": "2026-11-27",
     "source_file": "SYN-0001_documents_content.xml"
   }
   ```

2. Doplň `resources` na cílové FHIR resource, např. `["DocumentReference"]`.
3. Změň `status` na `"mapped"`.
4. Pro nový klinický resource doplň mapování v `src/xml_parser/mapping.py`
   a test.

### Přidání nového Item klíče

1. Parser zapíše klíč do `spec/item_keys.json` jako `"status": "unmapped"`.
2. Doplň `targets` nebo nastav `"status": "raw"`, pokud má zůstat jen
   v raw metadatech.
3. Pokud má být mapovaný, doplň odpovídající logiku a test.

## Číselníky (kódované hodnoty)

Kódy se doplňují jen tam, kde to pravidlo výslovně dovoluje. Zdrojová hodnota
zůstává vždy i v `source-metadata` extension.

| Zdroj | Cíl | Kanonický systém |
|---|---|---|
| `DG`, `DGH`, `DGZakladni`, `DGPrijeti`, `DGOperace`, `DGOperacni`, `REDCap/@dg` | `Condition.code`, `*.reasonCode` | MKN-10: `https://uzis.cz/terminology/CodeSystem/mkn-10` + volitelně WHO ICD-10 |
| `ATC` | `MedicationRequest.medicationCodeableConcept.coding` | ATC CZ: `https://sukl.cz/terminology/CodeSystem/dlp-atc` |
| `TypDokumentu` | `DocumentReference.type` | lokální `{base_url}/CodeSystem/typ-dokumentu` |

- **MKN-10** – český národní číselník (HL7 Czech Terminology IG, OID
  `1.2.203.24341.11.2.1`). Kód se bere jako první token, bez teček a velkými
  písmeny; musí odpovídat `^[A-Z]\d{2,4}$`. Co neodpovídá, zůstane jen jako
  `code.text`, žádný kód se nevymýšlí.
- **WHO ICD-10** – druhý `coding` se přidá jen pro kódy uvedené v
  `spec/icd10_map.json` (MKN-10 kód → ICD-10 kód s tečkou a display). Kód, který
  v mapě není, dostane jen MKN-10; nic se nedovozuje.
- **ATC CZ** (`dlp-atc`, SÚKL) – česká národní verze WHO ATC. Kódy v datasetu
  (`A02BC02`, `B01AB05`, …) jsou kódy ATC a používají se beze změny.

Číselníky nejsou součástí repozitáře. Oficiální zdroje:
<https://hl7.cz/terminology/> (MKN-10, ATC CZ, DLP) a
<https://hl7.eu/fhir/base/> (evropské core profily).

## Interoperabilita

- Všechny resources (i `Bundle`) mají `language: "cs"`.
- `meta.profile` se deklaruje jen tam, kde resource prokazatelně splňuje
  požadavky profilu:
  - `Patient` → `patient-eu-core`,
  - `Condition` → `condition-eu-core`,
  - `Procedure` → `procedure-eu-core` (jen když má `code` i `performed[x]`),
  - `MedicationRequest` → `medicationRequest-eu-core`,
  - `AllergyIntolerance` → `allergyIntolerance-eu-core` (jen když má `code`),
  - vitální `Observation` → `http://hl7.org/fhir/StructureDefinition/vitalsigns`.
- Dataset nemá jméno ani datum narození. Povinné `Patient.name` a
  `Patient.birthDate` jsou proto označené `data-absent-reason = unknown`
  podle HL7 Europe „Handling Missing Data“; nic se nevymýšlí.
- `DiagnosticReport` se proti EU profilu **neprohlašuje**:
  `diagnosticReport-eu-core` vyžaduje extension `DiagnosticReportCompositionR5`.
- `Encounter.identifier` nese pseudonym případu (stejný systém jako
  `Patient.identifier`).
- Každý resource má `text.status = "generated"` a `text.div` s krátkým souhrnem
  z už existujících polí (bez nových klinických údajů). Tím mizí warning `dom-6`.
- Lokální `StructureDefinition` pro `source-*` extensiony a
  `CodeSystem/typ-dokumentu` jsou v `src/xml_parser/ig/`. Díky tomu projde
  striktní validace i bez `-extension any`; při novém `TypDokumentu` nebo novém
  raw klíči je potřeba IG doplnit.
- Každý bundle obsahuje `CodeSystem/typ-dokumentu` (`content: "fragment"`) se
  všemi mapovanými `TypDokumentu`, aby byly lokální kódy dohledatelné.

### Vitální funkce

`Observation` pro vitální funkce má `category` = `vital-signs`, kód LOINC
a jednotku UCUM:

| Zdroj | LOINC | Jednotka (UCUM) |
|---|---|---|
| `Vyska` | `8302-2` | `cm` |
| `Vaha` | `29463-7` | `kg` |
| `Teplota` | `8310-5` | `Cel` |
| `Tep` | `8867-4` | `/min` |
| `Dechu` | `9279-1` | `/min` |
| `Systolicky` + `Diastolicky` | panel `85354-9` (komponenty `8480-6`, `8462-4`) | `mm[Hg]` |

Zdrojové české klíče zůstávají v `code.text` (u panelu je text `Krevní tlak`).
Tlak je jeden panel s komponentami, jak vyžaduje FHIR profil `bp`.

### Ověření proti EU profilům

Oficiální HL7 validátor s balíčky `hl7.fhir.eu.base#2.0.1`,
`hl7.fhir.cz.terminology#0.3.0` a lokálním IG:

```sh
java -jar validator_cli.jar bundle.json -version 4.0.1 \
  -ig hl7.fhir.eu.base#2.0.1 -ig hl7.fhir.cz.terminology#0.3.0 \
  -ig src/xml_parser/ig -tx n/a
```

Pro SYN-0001 vychází **0 errors**; zůstávají jen warnings (best-practice
`performer`, metadata-only attachment bez MIME typu, offline terminologie).
Na vzorku 10 případů zůstává **6 errors typu `ait-1`** u `AllergyIntolerance`:
zdroj neobsahuje `clinicalStatus` a FHIR ho vyžaduje, pokud
`verificationStatus` není `entered-in-error`. Validátor nepřijímá
`data-absent-reason` u required binding `allergyintolerance-clinical`. Podle
rozhodnutí z 2026-11-29 se stav **nevymýšlí** a `ait-1` zůstává známou datovou
mezerou.

### Zatím nedělané (další kroky)

- `AllergyIntolerance.clinicalStatus`: zdroj ho neobsahuje; dohodnuto ho
  nevymýšlet. Pokud bude potřeba čistá validace, doplnit stav do zdrojového
  exportu (nebo ho klinicky schválit jako `active`/`unconfirmed`).
- `Observation.performer` a MIME typ u metadata-only attachments: zdroj je
  nemá, takže zůstávají warnings; doplní se, až budou ve zdrojových datech.
- LOINC kódy typů dokumentů v `DocumentReference.type` (např. propouštěcí
  zpráva `18842-5`).
- EU Hospital Discharge Report (`Bundle` + `Composition`, `hl7.eu/fhir/hdr`).

## Žádný fallback

Parser nikdy nenahrazuje chybějící hodnotu jiným polem ani výchozím textem.
Pokud povinný zdrojový údaj chybí, resource se nevytvoří a zapíše se error.
Výjimkou je pouze strukturální minimum FHIR v `fhir_defaults.json`.

Metadata-only `DocumentReference` má `attachment.title` nastavený na zdrojový
`TypDokumentu`. IRIS for Health odmítá zcela prázdný `Attachment`; title není
náhrada MIME typu ani vymyšlená klinická hodnota.
