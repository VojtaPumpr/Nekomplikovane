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
| `spec/dataset.json` | anchor, timezone, base URL, verze |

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
| `DG`, `DGH`, `DGZakladni`, `DGPrijeti`, `DGOperace`, `DGOperacni`, `REDCap/@dg` | `Condition.code`, `*.reasonCode` | MKN-10: `https://uzis.cz/terminology/CodeSystem/mkn-10` |
| `ATC` | `MedicationRequest.medicationCodeableConcept.coding` | ATC CZ: `https://sukl.cz/terminology/CodeSystem/dlp-atc` |
| `TypDokumentu` | `DocumentReference.type` | lokální `{base_url}/CodeSystem/typ-dokumentu` |

- **MKN-10** – český národní číselník (HL7 Czech Terminology IG, OID
  `1.2.203.24341.11.2.1`). Kód se bere jako první token, bez teček a velkými
  písmeny; musí odpovídat `^[A-Z]\d{2,4}$`. Co neodpovídá, zůstane jen jako
  `code.text`, žádný kód se nevymýšlí.
- **ATC CZ** (`dlp-atc`, SÚKL) – česká národní verze WHO ATC. Kódy v datasetu
  (`A02BC02`, `B01AB05`, …) jsou kódy ATC a používají se beze změny.

Číselníky nejsou součástí repozitáře. Oficiální zdroje:
<https://hl7.cz/terminology/> (MKN-10, ATC CZ, DLP) a
<https://hl7.eu/fhir/base/> (evropské core profily). Parser evropské profily
nevyžaduje – výstupem jsou čisté FHIR R4 resources bez `meta.profile`.

## Žádný fallback

Parser nikdy nenahrazuje chybějící hodnotu jiným polem ani výchozím textem.
Pokud povinný zdrojový údaj chybí, resource se nevytvoří a zapíše se error.
Výjimkou je pouze strukturální minimum FHIR v `fhir_defaults.json`.

Metadata-only `DocumentReference` má `attachment.title` nastavený na zdrojový
`TypDokumentu`. IRIS for Health odmítá zcela prázdný `Attachment`; title není
náhrada MIME typu ani vymyšlená klinická hodnota.
