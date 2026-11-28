# Lokální IG pro `source-*` extensiony

Tento balíček definuje `StructureDefinition` pro extensiony, které parser
přidává ke zdrojovým datům:

| Extension | Význam |
|---|---|
| `source-file` | název zdrojového XML souboru |
| `source-field` | konkrétní zdrojové pole (`field`, `value`) |
| `source-relative-datetime` | původní relativní časy (`D±N`, `D±N HH:MM:SS`) |
| `source-metadata` | raw metadata z XML (atributy, `Metadata/Item`, `Note`) |

Součástí je i `CodeSystem-typ-dokumentu.json`, aby validátor znal lokální kódy
`DocumentReference.type`. Když přibude nový `TypDokumentu`, je potřeba tento
CodeSystem přegenerovat (stejně jako `source-metadata` slices).

Definice odpovídají tomu, co parser skutečně generuje. Když parser začne
používat nový klíč nebo atribut, je potřeba doplnit odpovídající slice
v `StructureDefinition-source-metadata.json` (nebo změnit reprezentaci raw
metadat na JSON string).

## Validace

Bez tohoto IG hlásí oficiální validátor u každého resource
„extension could not be found“. S ním projde striktní validace bez
`-extension any`:

```sh
java -jar validator_cli.jar bundle.json -version 4.0.1 \
  -ig hl7.fhir.eu.base#2.0.1 \
  -ig hl7.fhir.cz.terminology#0.3.0 \
  -ig src/xml_parser/ig \
  -tx n/a
```

`-tx n/a` vypíná terminologický server; u lokálních a českých číselníků pak
zůstávají jen warnings, ne errors.
