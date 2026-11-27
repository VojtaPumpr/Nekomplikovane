# Technické zadání – LLM modul pro klasifikaci komplikací (Clavien–Dindo)

> Navazuje na `zadani.md` (zadání výzvy) a na architekturu aplikace (pacienti, lékaři, personál jen pro čtení, desktop + mobil, časová osa).
> Tento dokument popisuje **jen část „LLM + harness kolem něj“**: od FHIR dat jedné hospitalizace po výsledek klasifikace uložený zpět do FHIR, plus evaluační skript.
> Hodnoty označené *(výchozí)* jsou konfigurovatelné a ladí se na datech.

---

## 1. Cíl modulu

Pro jeden případ (jedna operace + hospitalizace = jeden element `<Operation>` ve vstupním XML) vrátit:

1. **Stupeň CDC pacienta**: `I | II | IIIa | IIIb | IVa | IVb | V`, případně `none` (bez komplikace) nebo `not_assigned` (nepřiděleno kvůli nejistotě) + **množinu kandidátů**.
2. **Seznam komplikací**: u každé popis, den vzniku, léčba, stupeň a citace.
3. **Citace z dokumentů**: dokument, den, pozice v originálním textu, doslovný text.
4. **Míru jistoty**: číslo 0–1 a úroveň `high | medium | low`.
5. **Varování**: strukturovaný seznam (kód, závažnost, zpráva).
6. **Stav a verzi**: `preliminary` / `final` / `amended`, verze modelu, promptu, pravidel a harnessu, čas.
7. **Podporu opravy lékařem**: potvrzení nebo změna stupně s důvodem a auditní stopou.

Mimo modul je samostatný **evaluační skript** (kap. 12). Jak se používají labely a trénovací data, popisuje kap. 14.

**Model:** momentálně **jeden model**, volaný přes **OpenAI-kompatibilní API**, aby šel v produkci bez úprav kódu nahradit lokálním modelem (kap. 13). Ensemble = více běhů téhož modelu.

Modul je samostatný Python balíček (pracovně `cdc_harness`) ovladatelný z CLI (evaluace, dávky) i přes API (aplikace). UI ani převod XML → FHIR v něm nejsou.

---

## 2. Architektura – přehled

```
FHIR (IRIS)                                                     FHIR (IRIS)
  Patient, Encounter,        ┌──────────────────────────────┐     Observation (CDC),
  Procedure,          ─────▶ │ 0 příprava textu + segmentace │     Condition (komplikace),
  DocumentReference          │ 1 few-shot retrieval (IRIS VS)│ ──▶ Provenance, Device
                             │ 2 LLM extrakce  × N běhů      │
                             │ 3 ověření citací              │     + JSON výsledek pro API
                             │ 4 pravidla CDC (deterministic)│
                             │ 5 agregace, jistota, varování │
                             │ 6 sestavení výstupu + FHIR    │
                             └──────────────────────────────┘
```

Princip: **LLM čte text a vytahuje události, stupeň počítají deterministická pravidla.** LLM nikdy nevrací pozice znaků ani finální stupeň pacienta.

---

## 3. Vstup

### 3.1 Kontrakt

Vstupem je ID `Encounter` (nebo FHIR Bundle) s těmito zdroji:

| Zdroj | Obsah | Zdroj v XML |
|---|---|---|
| `Patient` | pseudonym (`SYN-0001`) | `PatientDocuments` |
| `Encounter` | hospitalizace, `period` = příjem–propuštění | `Operation/@DTPrijeti`, `@DTPropusteni` |
| `Procedure` | operace, `performedPeriod`, název | `Operation/@op_start`, `@op_end`, `OPE.Protokol` |
| `Condition` | diagnóza (C25.0) | `REDCap/@dg` |
| `DocumentReference` | 1 dokument = 1 zdroj, text v `content.attachment` | `Document/Content` |

Sledované okno případu: `Operation/@window_start` – `@window_end` (např. D-3 až D+30), uložené v extension na `Encounter`.

### 3.2 Požadavky na `DocumentReference` (zajišťuje převod XML → FHIR)

- `type.text` = `TypDokumentu` (`INP.Epikriza`, `OPE.Protokol`, …).
- `date` = `DateTimeofDocument`, jinak `DateStart`.
- Text = **přesně** `Content` po dekódování XML entit, beze změn (včetně úvodních mezer a prázdných řádků). Na tomto řetězci se počítají pozice citací.
- Metadata (`Item Key=…`) jako extension. **Do LLM se neposílají.**
- Dokumenty bez textu (`metadata only`, `retrieve failed`) se uloží taky, bez přílohy, s extension `retrieval-note` = obsah `<Note>`.
- Duplicitní dokumenty (např. dvě `PAC.Anamneza`) se **neodstraňují ani neslučují**.

### 3.3 Relativní časy

Data jsou relativní k operaci (`D+5 05:43:00`). Převod:

- kotva *(výchozí)*: `D+0` = `2000-01-01`, tj. `D+5 05:43:00` → `2000-01-06T05:43:00`,
- původní řetězec v extension `relative-time` (UI zobrazuje „D+5 05:43“),
- v harnessu se pracuje s celým číslem `day_offset` (−3, 0, 5, …) a časem.

---

## 4. Krok 0 – příprava textu a segmentace

1. Načti všechny `DocumentReference` případu, které **mají text**, a seřaď je podle `date` (při shodě podle pořadí v XML).
2. Dokumenty bez textu nejdou do promptu, ale zapíšou se do kontroly úplnosti (kap. 9, `INCOMPLETE_DOCUMENTATION`).
3. **Segmentace po řádcích:** `Content.split('\n')`, číslováno od 1 podle **původních** řádků. Prázdné řádky se do promptu nevypisují, ale číslo spotřebují.
4. **ID úseku:** `{doc_id}:L{n}`, kde `doc_id` = `D01, D02, …` podle pořadí, např. `D17:L3`.
5. **Mapa úseků** (drží harness, LLM ji nevidí): `segment_id → (DocumentReference.id, start_offset, end_offset)` v originálním textu.
6. **Formát pro LLM:**

```
=== [D17 | D+5 05:43 | INP.Epikriza | pooperační] ===
[D17:L1] EPIKRÍZA: D+5
[D17:L2] Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]
[D17:L4] Dg. souhrn:
...
[D17:L10] Od noci nauzea, 2x zvracela, opětovně zavedena NGS, odvedeno 300 ml stagnační sekrece, antiemetika (Degan, Torecan).
```

7. Každý dokument se v hlavičce označí `předoperační` (před `op_start`), `operace` (OPE.Protokol) nebo `pooperační`. Dokumenty mimo okno `window_start`–`window_end` se neposílají.
8. **Kontrola délky:** spočítej tokeny promptu. Pokud přesáhne limit modelu, vynech nejdřív předoperační dokumenty kromě anesteziologického vyšetření a přidej varování `CONTEXT_TRUNCATED`. Pooperační dokumenty se nevynechávají nikdy.

---

## 5. Krok 1 – few-shot retrieval (IRIS Vector Search)

### 5.1 Index (jednorázově, jen z **train** splitu)

- **Text k embedování:** pooperační průběh, tj. texty pooperačních dokumentů (`INP.Epikriza` od D+0, `OPE.Protokol`) + sekce `PRŮBĚH HOSPITALIZACE` ze `INP.ZaverecnaZprava`.
- **Embedding model:** multilinguální s podporou češtiny *(výchozí `intfloat/multilingual-e5-large`)*, počítaný v Pythonu (lokálně, pokud data nesmí ven). E5 má limit 512 tokenů, proto text rozdělit na chunky a embeddingy zprůměrovat (mean pooling + normalizace).
- **Excerpt do promptu:** zkrácený pooperační průběh (*výchozí* max ~1 500 tokenů), přednostně řádky s událostmi.
- **Zdůvodnění:** krátké (2–4 věty), vygenerované LLM, které dostane excerpt **a správný stupeň**. Aspoň vzorek ručně zkontrolovat.
- **Tabulka v IRIS:**

```sql
CREATE TABLE cdc.FewShotCase (
  CaseId      VARCHAR(64),
  Split       VARCHAR(16),        -- vždy 'train'
  Grade       VARCHAR(16),        -- I, II, IIIa, ..., none
  Excerpt     VARCHAR(32000),
  Rationale   VARCHAR(4000),
  Embedding   VECTOR(DOUBLE, 1024)
)
```

### 5.2 Dotaz

- Spočítej embedding stejným postupem pro aktuální případ.
- **Výběr po třídách:** pro každou třídu vezmi top-1 podle `VECTOR_COSINE` a pak top-k nejpodobnějších celkově, bez duplicit *(výchozí: 1 na třídu pro IIIa, IIIb, IVa, IVb + 2 nejpodobnější celkově, max 6 příkladů)*. Čistá podobnost by vracela hlavně I/II.

```sql
SELECT TOP 1 CaseId, Grade, Excerpt, Rationale
FROM cdc.FewShotCase
WHERE Grade = ?
ORDER BY VECTOR_COSINE(Embedding, TO_VECTOR(?, DOUBLE)) DESC
```

- **Žádný únik dat:** index obsahuje jen train. Při evaluaci na train (cross-validation) vynechej aktuální `CaseId`.
- Few-shot jde vypnout v konfiguraci (pro ablaci).

---

## 6. Krok 2 – LLM extrakce

### 6.1 Obsah promptu

**System prompt** (verzovaný soubor, např. `prompts/extract_v1.md`):

1. **Role a úkol:** najdi pooperační komplikace a jak se řešily. **Neurčuj** stupeň pacienta.
2. **Definice komplikace:** odchylka od očekávaného pooperačního průběhu.
3. **Typy léčby** (enum, kap. 6.3) s příklady.
4. **Co komplikace není:**
   - plánovaná pooperační péče: plánovaný pobyt na JIP po výkonu, profylaktická ATB, preventivní somatostatin, plánované drény, NGS/NJS zavedené při operaci, epidurální analgezie, LMWH profylaxe,
   - události během operace („peroperačně“),
   - stav před operací (vstupní anamnéza, předoperační výkony např. biliární stent),
   - plánované kontroly a odstranění drénů, katetrů a stehů.
5. **Negace a vyloučení:** „bez známek infekce“, „ATB profylaxe ukončena“, „bez nutnosti terapie“.
6. **Citace:** vždy `segment_id` + **doslovný** úsek z daného řádku, nic nedomýšlet.
7. **Chybějící informace:** `unknown` (typicky anestezie u zákroku, počet selhávajících orgánů).
8. **Závěrečná zpráva není autorita:** komplikace se hledá v průběhu, i když propouštěcí zpráva píše „bez komplikací“.
9. **Okno:** jen události od začátku operace do konce okna případu.

**User prompt:**
1. Hlavička případu: operace, `D+0` = den operace, příjem, propuštění, diagnóza, okno.
2. Few-shot příklady (pokud zapnuto): `Excerpt`, `Grade`, `Rationale`.
3. Dokumenty ve formátu z kap. 4.

### 6.2 Volání

- Vždy přes klienta z kap. 13 (OpenAI-kompatibilní API), nikdy přímo přes SDK konkrétního poskytovatele.
- Výstup přes **structured output / JSON schema** (adaptér v kap. 13). Kde to server neumí, JSON mode + validace.
- Validace Pydantic modelem. Při chybě opakuj *(výchozí max 2×)*. Pak ten běh zahoď a přidej varování `INVALID_LLM_OUTPUT`.
- **N nezávislých běhů téhož modelu** *(výchozí N = 5, temperature 0.7)*. Pro rychlý režim N = 1, temperature 0.
- Loguj prompt, odpověď, tokeny a latenci.

### 6.3 Výstupní schéma extrakce (jeden běh)

```json
{
  "complications": [
    {
      "id": "C1",
      "description": "nauzea, zvracení, stagnační sekrece z NGS",
      "onset_day": 5,
      "evidence": [
        { "segment_id": "D17:L10", "quote": "Od noci nauzea, 2x zvracela" }
      ],
      "treatments": [
        {
          "type": "bedside_procedure",
          "detail": "opětovné zavedení NGS",
          "anesthesia": "none",
          "segment_id": "D17:L10",
          "quote": "opětovně zavedena NGS"
        },
        {
          "type": "grade1_drug",
          "detail": "antiemetika",
          "anesthesia": "not_applicable",
          "segment_id": "D17:L10",
          "quote": "antiemetika (Degan, Torecan)"
        }
      ],
      "icu": { "admitted": false, "planned": false },
      "organ_dysfunction": { "count": 0, "organs": [], "evidence": [] },
      "death": false
    }
  ]
}
```
*(Ilustrační příklad. Správný stupeň určují labely a pravidla.)*

**Enum `treatment.type`:**

| Hodnota | Příklady |
|---|---|
| `observation_only` | jen sledování |
| `grade1_drug` | analgetika, antiemetika, antipyretika, diuretika, elektrolyty |
| `physiotherapy` | RHB |
| `bedside_wound_opening` | otevření rány u lůžka |
| `bedside_procedure` | znovuzavedení NGS, močového katetru |
| `other_drug` | ATB (léčebná), terapeutická antikoagulace, jiné léky navíc |
| `transfusion` | krevní deriváty |
| `parenteral_nutrition` | TPN |
| `intervention_endoscopic` | ERCP, endoskopická hemostáza |
| `intervention_radiological` | punkce, drenáž pod UZ/CT, embolizace |
| `intervention_surgical` | revize, reoperace |
| `icu_management` | (ne)plánovaný překlad / léčba na JIP kvůli komplikaci |
| `death` | úmrtí |

**Enum `anesthesia`:** `general | local | none | unknown | not_applicable`.

---

## 7. Krok 3 – ověření citací

Pro každou citaci (`evidence`, `treatments`, `organ_dysfunction.evidence`):

1. `segment_id` musí existovat. Jinak `CITATION_NOT_FOUND`.
2. Hledej `quote` **jen v tom úseku**:
   1. přesná shoda,
   2. shoda po normalizaci (bílé znaky, velikost písmen),
   3. fuzzy shoda (`rapidfuzz.partial_ratio` ≥ *90*) → varování `CITATION_FUZZY_MATCH`, offsety podle nejlepšího zarovnání.
3. Když se citace nenajde ani v sousedních řádcích (±1, kvůli zalomení), je **neověřená**.
4. Výstup citace: `document_reference_id`, `segment_id`, `start`, `end` (offsety v originálním `Content`), `quote_verbatim` (výřez z originálu), `match`: `exact | normalized | fuzzy`.
5. **Pravidlo:** léčba, jejíž jediná citace je neověřená, se do výpočtu stupně nezapočítá a přidá se varování.

---

## 8. Krok 4 – pravidla CDC (deterministická)

Pravidla jsou v konfiguraci (`rules/cdc_v1.yaml`) a ladí se na train datech.

### 8.1 Stupeň komplikace = nejvyšší stupeň přes její ověřené léčby

| Podmínka | Stupeň |
|---|---|
| `death` | V |
| `icu_management` a `organ_dysfunction.count ≥ 2` | IVb |
| `icu_management` a `count = 1` | IVa |
| `icu_management` a `count` neznámý / 0 | {IVa, IVb} → `ORGAN_COUNT_UNKNOWN` |
| `intervention_*` a `anesthesia = general` | IIIb |
| `intervention_*` a `anesthesia ∈ {local, none}` | IIIa |
| `intervention_*` a `anesthesia = unknown` | {IIIa, IIIb} → `ANESTHESIA_UNKNOWN` |
| `other_drug`, `transfusion`, `parenteral_nutrition` | II |
| `grade1_drug`, `physiotherapy`, `bedside_wound_opening`, `observation_only` | I |
| `bedside_procedure` | *konfigurovatelné, výchozí I*, ověřit proti labelům |

Výsledkem je vždy **množina** kandidátů (většinou jednoprvková).

### 8.2 Stupeň pacienta

- Žádná komplikace → `none`.
- Jinak „maximum“ přes komplikace na pořadí `I < II < IIIa < IIIb < IVa < IVb < V`. U množin: kandidáti pacienta = možná maxima. Příklad: komplikace {II} a {IIIa, IIIb} → {IIIa, IIIb}.

---

## 9. Krok 5 – agregace běhů, jistota, varování

### 9.1 Agregace N běhů

1. Pro každý platný běh spočítej kandidáty pacienta.
2. Hlasování: běh s jednoprvkovou množinou dává 1 hlas danému stupni. Běh s víceprvkovou dává každému kandidátovi 1/|množina|.
3. `final_grade` = stupeň s nejvíce hlasy. `agreement` = jeho podíl hlasů (0–1).
4. Komplikace pro výstup se berou z běhu, který se s `final_grade` shoduje a má nejvíce ověřených citací.

### 9.2 Míra jistoty

- `confidence_score` = `agreement` × penalizace *(výchozí: × 0.8 za každé `critical` varování, × 0.9 za každé `warning`)*.
- `confidence_level` podle prahů *(výchozí high ≥ 0.85, medium ≥ 0.6, jinak low)*. **Prahy se kalibrují na test splitu** tak, aby `high` odpovídalo cílové přesnosti *(např. ≥ 95 %)*.
- `low` → `grade = not_assigned`, `candidates` = stupně s nenulovými hlasy (seřazené).
- Číslo, které by model uvedl sám o sobě, se **nepoužívá**.

### 9.3 Varování

| Kód | Závažnost | Kdy |
|---|---|---|
| `INCOMPLETE_DOCUMENTATION` | warning | v okně je dokument bez textu (`retrieve failed`, `metadata only`) |
| `MISSING_KEY_DOCUMENT` | critical | chybí text `OPE.Protokol` nebo `INP.ZaverecnaZprava` |
| `CITATION_NOT_FOUND` | warning | citace neověřena (u léčby určující stupeň: critical) |
| `CITATION_FUZZY_MATCH` | info | citace nalezena jen přibližně |
| `ANESTHESIA_UNKNOWN` | warning | zákrok bez známé anestezie |
| `ORGAN_COUNT_UNKNOWN` | warning | JIP bez jasného počtu selhávajících orgánů |
| `RUN_DISAGREEMENT` | warning | `agreement` < 1 |
| `INVALID_LLM_OUTPUT` | warning | některý běh se nepodařilo zvalidovat |
| `CONTEXT_TRUNCATED` | warning | prompt byl zkrácen |
| `DISCHARGE_CONTRADICTION` | info | závěrečná zpráva tvrdí „bez komplikací“, ale nalezena komplikace (nebo naopak) |

Každé varování má `code`, `severity`, `message` (česky, pro lékaře) a volitelně `related` (ID komplikace nebo citace).

---

## 10. Krok 6 – výstup

### 10.1 JSON výsledek (API)

```json
{
  "analysis_id": "an-000123",
  "case_id": "SYN-0001",
  "encounter_id": "Encounter/456",
  "status": "preliminary",
  "grade": "I",
  "candidates": ["I"],
  "confidence": { "score": 0.92, "level": "high", "agreement": 1.0, "runs_valid": 5, "runs_total": 5 },
  "complications": [
    {
      "id": "C1",
      "description": "nauzea, zvracení, stagnační sekrece z NGS",
      "onset_day": 5,
      "grade_candidates": ["I"],
      "treatments": [
        { "type": "bedside_procedure", "detail": "opětovné zavedení NGS", "anesthesia": "none",
          "citation_ids": ["cit-2"] }
      ],
      "citation_ids": ["cit-1", "cit-2", "cit-3"]
    }
  ],
  "citations": [
    {
      "id": "cit-1",
      "document_reference_id": "DocumentReference/doc-17",
      "document_type": "INP.Epikriza",
      "relative_time": "D+5 05:43",
      "segment_id": "D17:L10",
      "start": 412, "end": 439,
      "quote": "Od noci nauzea, 2x zvracela",
      "match": "exact"
    }
  ],
  "warnings": [
    { "code": "DISCHARGE_CONTRADICTION", "severity": "info",
      "message": "Závěrečná zpráva uvádí průběh bez chirurgických komplikací, v průběhu nalezena komplikace C1." }
  ],
  "version": {
    "harness": "0.1.0", "model": "<název-modelu>", "prompt": "extract_v1",
    "rules": "cdc_v1", "embedding": "multilingual-e5-large", "few_shot": true, "n_runs": 5
  },
  "created_at": "2026-11-28T10:15:00Z",
  "review": null
}
```
*(Ilustrační hodnoty.)*

`complications[].onset_day` + `citations[].relative_time` slouží přímo jako data pro **časovou osu**.

### 10.2 Mapování do FHIR

| Co | FHIR |
|---|---|
| Stupeň pacienta | `Observation` (code = „Clavien-Dindo grade“), `valueCodeableConcept` z vlastního CodeSystem (`I…V`, `none`, `not-assigned`), `subject`, `encounter`, `focus` → `Procedure` (operace), `status` |
| Jistota | `Observation.component`: `confidence-score` (valueQuantity), `confidence-level` (valueCodeableConcept) |
| Kandidáti | extension `grade-candidates` |
| Komplikace | `Condition` (category „postoperative-complication“, `code.text`, `onsetDateTime`, `evidence.detail` → `DocumentReference`) + `Observation` se stupněm komplikace, navázaná přes `hasMember` na `Observation` pacienta |
| Citace | extension `citation` (document, segment, start, end, quote, match) na `Observation` komplikace |
| Zdrojové dokumenty | `Observation.derivedFrom` → `DocumentReference` |
| Varování | extension `analysis-warning` (code, severity, message) |
| Verze | `Observation.device` → `Device` (AI model, `version[]`: harness, model, prompt, rules, embedding) |
| Audit | `Provenance` pro každou verzi: `target` = verze `Observation`, `agent` = `Device` (AI) nebo `Practitioner` (lékař), `activity`, `reason` |

URL vlastních extensions a CodeSystem pod jednou doménou týmu, např. `https://<tym>/fhir/StructureDefinition/...`.

### 10.3 Stavy

- `preliminary`: výstup AI, nepotvrzený. **Pacient ho nevidí.**
- `final`: potvrzeno nebo opraveno lékařem.
- `amended`: změna po `final`.
- Každá změna = nová verze zdroje (FHIR versioning). Původní výstup AI se nikdy nepřepisuje.

---

## 11. Oprava lékařem (human-in-the-loop)

### 11.1 Akce

| Akce | Vstup | Efekt |
|---|---|---|
| Potvrdit | — | `status: final`, `Provenance` (lékař, „confirm“) |
| Změnit stupeň | nový stupeň (výběr z `I…V`, `none`), **povinný důvod**: kategorie (`missed_complication`, `wrong_severity`, `not_a_complication`, `anesthesia_info`, `other`) + volný text | nová verze `Observation`, `status: final` (nebo `amended`), `Provenance` s důvodem |
| Označit citaci jako chybnou | ID citace (+ poznámka) | uloženo do review, citace v UI přeškrtnutá |
| Označit komplikaci „není komplikace“ | ID komplikace | uloženo do review, přepočet se nedělá automaticky, stupeň určí lékař |

### 11.2 API

```
POST /analyses                    { "encounter_id": "...", "mode": "full|fast" }  → analysis_id
GET  /analyses/{id}               → JSON výsledek (kap. 10.1)
GET  /encounters/{id}/analyses    → historie verzí
POST /analyses/{id}/review        { "action": "confirm|change_grade|flag_citation|flag_complication",
                                    "grade": "...", "reason_code": "...", "reason_text": "...",
                                    "target_id": "..." }
```

Oprávnění řeší aplikace: `review` smí jen role lékař, personál jen čte, pacient vidí jen `final`.

### 11.3 Využití oprav

Export oprav (`corrections.jsonl`) jde použít jako nové few-shot příklady, ale **nikdy** z případů v test/unseen splitu.

---

## 12. Evaluace (samostatný skript)

### 12.1 CLI

```
cdc index-train  --split train                    # naplní IRIS FewShotCase
cdc classify     --case SYN-0001 [--mode fast]    # jeden případ → JSON
cdc eval         --split test --config cfg.yaml --out runs/<datum>_<nazev>/
cdc baseline     --split test --out runs/...      # zero-shot: jeden prompt „vrať stupeň“
cdc labels-stats                                  # rozložení tříd po splitech (kap. 14.3)
cdc predict      --split unseen --out runs/...    # predikce bez labelů
```

### 12.2 Metriky

| Metrika | Poznámka |
|---|---|
| Accuracy | hlavní kritérium výzvy |
| **Macro-F1** | hlavní kritérium (vzácné třídy) |
| Precision / Recall / F1 po třídách | zvlášť sledovat IVa, IVb |
| Confusion matrix | CSV + obrázek |
| Coverage | podíl případů s přiděleným stupněm |
| Accuracy na pokrytých | přesnost tam, kde model stupeň přidělil |
| Strict accuracy | `not_assigned` = chyba (pro férové srovnání s baseline) |
| Kalibrace | přesnost po úrovních `high/medium/low` a podle binů `confidence_score` |
| Citation validity | podíl ověřených citací (`exact/normalized/fuzzy/not_found`) |
| ±1 stupeň | volitelné, ordinální odchylka |
| Cena a čas | tokeny, latence na případ |

Pokud labely obsahují i „bez komplikace“, počítá se jako samostatná třída.

### 12.3 Výstupy běhu

`metrics.json`, `confusion_matrix.csv/.png`, `predictions.csv` (case_id, gold, pred, candidates, confidence, warnings), `report.md` (srovnání s baseline a předchozím během), kopie konfigurace a verzí.

### 12.4 Pravidla

- **train**: few-shot index, ladění pravidel a promptu.
- **test**: vývoj, kalibrace prahů.
- **unseen**: jen finální vyhodnocení, nic se na něm neladí.
- **Ablace:** bez few-shot, N = 1, bez pravidel (LLM vrací stupeň přímo).
- Robustnost na jiné specializaci nebo stylu: pokud organizátoři dodají data, samostatný běh `eval`.

---

## 13. Volání LLM – OpenAI-kompatibilní API

### 13.1 Požadavek

Veškerá komunikace s LLM jde přes **OpenAI-kompatibilní endpoint** `POST {base_url}/chat/completions`. Přepnutí mezi vývojovým (případně cloudovým) a produkčním lokálním modelem = **změna konfigurace** (`base_url`, `model`, klíč), ne kódu. V produkci nesmí data opustit nemocniční síť.

Toto rozhraní nabízejí mimo jiné:

| Server | Použití |
|---|---|
| **vLLM** | produkční nasazení na GPU serveru v nemocnici, podporuje vynucení JSON schématu |
| **Ollama** / **llama.cpp server** | vývoj, menší stroje |
| cloudové API kompatibilní s OpenAI | jen pro vývoj a jen pokud to pravidla pro data dovolí |

Volitelně lze použít knihovnu **LiteLLM** jako jednotného klienta.

### 13.2 Implementace

- Jeden modul `llm_client` s funkcí `complete(messages, json_schema, temperature, seed?) -> (text, usage)`. Nic jiného v kódu LLM nevolá.
- **Adaptér pro structured output:** podle `server_type` v konfiguraci pošle schéma správným způsobem (`response_format` s `json_schema` pro OpenAI/vLLM, `format` pro Ollama, gramatika pro llama.cpp). Fallback: JSON mode + validace Pydanticem a retry (kap. 6.2).
- Timeouty, retry při síťové chybě, logování tokenů a latence.
- API klíč jen z proměnné prostředí, nikdy v repozitáři.
- **Embeddingy** (kap. 5) se počítají vždy lokálně (`sentence-transformers`), nejdou přes externí API.

### 13.3 Jeden model

- Momentálně se používá **jeden model** pro všechny běhy. Ensemble = N běhů s nenulovou teplotou (kap. 6.2, 9.1).
- Model musí dobře zvládat **češtinu** a strukturovaný JSON výstup a musí jít **provozovat lokálně** (open-weight). Konkrétní model se vybere podle evaluace na test splitu.
- **Prompt a pravidla se ladí s tím modelem, který se bude nasazovat** (nebo s jeho lokální variantou). Prompt odladěný na velkém cloudovém modelu nemusí fungovat na menším lokálním.
- Rozšíření na více modelů později = změna konfigurace na seznam `{model, n}` a záznam všech modelů ve verzi. Agregace v kap. 9.1 s tím počítá už teď (hlasuje se po bězích).

---

## 14. Labely a trénovací data

### 14.1 Princip

- Labely = expertně přiřazené stupně CDC. Jsou jediný zdroj „pravdy“.
- **Nic se netrénuje ani nefine-tunuje.** LLM se používá hotový. Labely slouží ke čtyřem věcem:
  1. **měření** (evaluace, kap. 12),
  2. **few-shot příklady** (kap. 5): label je součástí příkladu a ze správného stupně se generuje zdůvodnění,
  3. **ladění promptu a pravidel** přes analýzu chyb (kap. 14.4),
  4. **kalibrace prahů jistoty** (kap. 9.2).

### 14.2 Načtení

- Modul `labels.load(path) -> DataFrame[case_id, grade, split, ...]`. Labely jsou v `dataset/labels.csv` (UTF-8, oddělovač `;`, CRLF; sloupce `pseudonym;operation;dindo_clavien;grade;dindo_clavien_raw;_sex;_age_at_op`, podrobně `zadani_cely_projekt.md` kap. 3.1). Loader přesto izolovat v jednom místě, labely FN Brno mohou mít jiný formát.
- `case_id` = `pseudonym`, stupeň ze sloupce `grade` (`0` = bez komplikací → `none`). Sloupec `dindo_clavien_raw` (stupeň + popis komplikace a léčby) uložit taky – hodí se pro few-shot zdůvodnění a analýzu chyb.
- Soubor nemá sloupec `split`; splity se berou z `dataset/splits.csv` (kap. 14.5).
- Napojení na případ přes ID případu (např. `SYN-0001`, ve vstupním XML jako pseudonym pacienta, ve FHIR `Patient.identifier`). Pokud má pacient víc operací, klíč = pacient + operace.
- Normalizace hodnot stupňů na `I, II, IIIa, IIIb, IVa, IVb, V, none` (různé zápisy jako „3a“, „IIIA“ apod.).
- Kontroly: případ bez labelu, label bez případu, neznámá hodnota → seznam v reportu, ne pád.
- Labely jsou jen na úrovni stupně pacienta (+ volný popis v `dindo_clavien_raw`), jednotlivé komplikace ani dny strukturovaně neobsahují.

### 14.3 Statistika

Příkaz `cdc labels-stats` vypíše počty a podíly tříd v každém splitu. Z toho se odvodí, jak vzácné jsou IVa/IVb, jak vypadá triviální baseline (nejčastější třída) a jak číst macro-F1.

### 14.4 Smyčka analýzy chyb

1. `cdc eval --split train` (few-shot s vynecháním aktuálního případu, kap. 5.2).
2. `predictions.csv` filtrovat na chyby a seřadit podle typu záměny (např. IIIb → II).
3. Chybné případy číst ručně: přehlédnutá událost? Plánovaná péče brána jako komplikace? Špatná anestezie? Chyba pravidla?
4. Upravit prompt (`prompts/extract_vN.md`, nová verze) nebo pravidla (`rules/cdc_vN.yaml`).
5. Znovu `eval` na train, pak kontrola na test. Výsledky porovnat v `report.md`.

Labely jsou jen na úrovni stupně pacienta (popis v `dindo_clavien_raw` pomůže při ručním čtení), takže jednotlivé kroky (extrakce, citace) se kontrolují čtením, ne automaticky.

### 14.5 Pravidla pro splity

Rozdělení `dataset/` na train/test vytvoří agent: deterministicky, stratifikovaně podle stupně, train 70 % / test 30 %, pevný seed v konfiguraci. Uloží do `dataset/splits.csv` (`pseudonym;split`), `labels.csv` se nemění. Vzácné třídy (V má jen 2 případy) musí mít zástupce v train i test, pokud to jde.

- **train:** few-shot index, analýza chyb, ladění promptu a pravidel.
- **test:** průběžná kontrola zlepšení a kalibrace prahů. **Neladit podle něj jednotlivé případy**, jinak budou čísla lepší, než ve skutečnosti jsou.
- **unseen:** jen finální měření. Labely k němu možná tým mít nebude (vyhodnotí organizátoři). Pipeline proto musí umět vyrobit predikce i bez labelů (`cdc predict --split unseen`).

---

## 15. Konfigurace

```yaml
llm:
  server_type: "vllm"              # vllm | ollama | llamacpp | openai
  base_url:    "http://localhost:8000/v1"
  api_key_env: "LLM_API_KEY"
  model:       "<open-weight-model>"
  temperature: 0.7
  max_retries: 2
  timeout_s:   120
runs:        { n: 5, fast_mode_n: 1 }
prompt:      { extract: "prompts/extract_v1.md" }
rules:       "rules/cdc_v1.yaml"
few_shot:    { enabled: true, per_class: [IIIa, IIIb, IVa, IVb], top_k_overall: 2, max_examples: 6 }
embedding:   { model: "intfloat/multilingual-e5-large", chunk_tokens: 480 }
citations:   { fuzzy_threshold: 90, neighbor_lines: 1 }
confidence:  { high: 0.85, medium: 0.6, critical_penalty: 0.8, warning_penalty: 0.9 }
time_anchor: "2000-01-01"
labels:      { path: "dataset/labels.csv", splits_path: "dataset/splits.csv", delimiter: ";", id_column: "pseudonym", grade_column: "grade", raw_column: "dindo_clavien_raw", none_value: "0" }
splits:      { train: 0.7, test: 0.3, stratify: true, seed: 42 }
```

---

## 16. Otevřené body (vyjasnit před implementací)

1. **Labely:** formát pro `dataset/` je vyřešený (kap. 14.2). Otevřené zůstává: máme labely k unseen / datasetu FN Brno a budou ve stejném formátu?
2. **Model a hardware:** který open-weight model (čeština + JSON)? Kde poběží během hackathonu (vlastní GPU, infrastruktura organizátorů)? Smí se během vývoje použít cloudové API, nebo už teď jen lokálně?
3. **Délka:** kolik tokenů má nejdelší případ? Vejde se do kontextu?
4. **Víc operací:** v `dataset/` má každý případ právě jednu `<Operation>` (`operation` = 1). V datech FN Brno jich může být víc – pak se klasifikuje každá zvlášť.
5. **`bedside_procedure`:** jak ho labelují experti (I, nebo jinak)? Doladit na train.

---

## 17. Akceptační kritéria

- [ ] Veškerá volání LLM jdou přes `llm_client` (OpenAI-kompatibilní API). Přepnutí na lokální server (vLLM/Ollama) je jen změna konfigurace.
- [ ] Embeddingy se počítají lokálně. V produkční konfiguraci neodchází žádná data mimo nemocniční síť.
- [ ] Labely se načtou, napojí na případy a `labels-stats` vypíše rozložení tříd.
- [ ] `classify` vrátí validní JSON podle kap. 10.1 pro všechny případy ve splitu (žádný pád).
- [ ] Každá citace má offsety, které v UI zvýrazní správné místo v originálním textu.
- [ ] Žádná léčba určující stupeň nestojí na neověřené citaci.
- [ ] Výsledek se uloží do IRIS FHIR jako `Observation` + `Condition` + `Provenance` + `Device`.
- [ ] Oprava lékařem vytvoří novou verzi a původní výstup AI zůstane dohledatelný.
- [ ] `eval` vytvoří všechny výstupy z kap. 12.3. Výsledek na test splitu je lepší než vlastní zero-shot baseline v accuracy i macro-F1.
- [ ] Few-shot index obsahuje jen train a při evaluaci nedochází k úniku.
