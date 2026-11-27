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
| `spec/code_mappings.json` | jediné explicitní převody hodnot, zatím `neguje` |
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

## Žádný fallback

Parser nikdy nenahrazuje chybějící hodnotu jiným polem ani výchozím textem.
Pokud povinný zdrojový údaj chybí, resource se nevytvoří a zapíše se error.
Výjimkou je pouze strukturální minimum FHIR v `fhir_defaults.json`.

Metadata-only `DocumentReference` má `attachment.title` nastavený na zdrojový
`TypDokumentu`. IRIS for Health odmítá zcela prázdný `Attachment`; title není
náhrada MIME typu ani vymyšlená klinická hodnota.
