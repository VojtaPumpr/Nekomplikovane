# Zadání projektu – „Komplikace mezi řádky“ (Hack jak Brno 2026)

> **Pro koho:** kódovací agent a vývojáři týmu. Dokument je zdroj pravdy pro implementaci všeho kromě převodu XML → FHIR (dělá kolega, viz kap. 3).
> **Související dokumenty v repozitáři (`documentation/`):**
> - `documentation/zadani.md` – zadání výzvy a InterSystems challenge,
> - `documentation/plan_implementace/zadani_llm_technicke.md` – technická specifikace LLM modulu (pipeline, schémata, pravidla CDC, evaluace),
> - `documentation/plan_implementace/zadani_llm_prehled.md` – lidsky čitelný přehled,
> - `documentation/UI_predbezny_navrh.png` – **předběžný** návrh UI.
>
> **Priorita při rozporu:** tento dokument > `zadani_llm_technicke.md` > ostatní. Změny LLM modulu vyvolané návrhem UI jsou v kap. 6.

---

## 0. Pravidla pro kódovacího agenta

1. Pracuj po milnících (kap. 13) **v daném pořadí**. Milník je hotový, až když projdou jeho akceptační kritéria a testy.
2. **Testy nesmí volat skutečné LLM ani síť.** Používej `FakeLLMClient` s nahranými odpověďmi (kap. 6.6). Skutečné LLM jen v ručně spouštěných příkazech `eval` / `classify`.
3. **Nikdy neměň originální text dokumentů.** Pozice citací se počítají na původním `Content`.
4. **Nic nemaž z klinických dat.** Zamítnutí, opravy a nové výsledky vznikají jako nové verze nebo nové záznamy.
5. Žádné tajné klíče v repozitáři. Konfigurace přes `.env` (commitnout jen `.env.example`).
6. **UI je předběžné.** Stav, data a volání API drž mimo vizuální komponenty, aby šlo UI překreslit bez zásahu do logiky (kap. 9.1).
7. Při nejasnosti zvol jednodušší variantu, zapiš ji do `documentation/DECISIONS.md` (datum, rozhodnutí, důvod) a pokračuj.
8. Logo FN Brno **nekresli ani nestahuj**. Tým dodá soubor `frontend/public/logo.svg`. Dokud neexistuje, zobraz textový placeholder „Fakultní nemocnice Brno“.
9. Demo data s osobními údaji (jména, rodná čísla, telefony) musí být **smyšlená**. Rodná čísla generuj tak, aby nebyla platná existující (např. prefix `99`).
10. Jazyk UI: čeština. Jazyk kódu a komentářů: angličtina.
11. **Testy musí jít spustit bez IRIS, bez sítě a bez stahování modelů** (kap. 11.1). IRIS testy jsou zvlášť označené a volitelné.
12. **Po každém milníku aktualizuj `documentation/PROGRESS.md`** (kap. 13.1). Pokud něco nejde (např. IRIS se nepodaří rozjet), zapiš to tam, použij náhradní řešení (in-memory úložiště) a pokračuj dalším milníkem. Nezasekávej se.
13. Dataset v `dataset/` (500 případů + labely, kap. 3.1) už v repozitáři je – **neměň ho a negeneruj místo něj vlastní**. Chybějící vstupy (odpovědi LLM, případné další XML pro specifické testy) **nahraď syntetickými** podle kap. 3.1 a 6.6 a jasně je označ jako syntetické. Nikdy je nevydávej za skutečná data.

---

## 1. Přehled systému

```
XML (FN Brno) ──▶ [Parser XML→FHIR] ──▶ IRIS for Health (FHIR server)
                      (kolega)                │        ▲
                                              ▼        │ výsledky (Observation, Condition,
                                    [Analysis worker]  │  MedicationStatement, Provenance…)
                                     LLM modul (cdc_harness)
                                              │
                    LLM brána UK (OpenAI-kompatibilní API)
                                              │
[Frontend – webová aplikace] ◀──REST──▶ [Backend API (FastAPI)] ◀──▶ IRIS (FHIR + SQL)
```

Komponenty, které implementuje agent:

| # | Komponenta | Popis | Kapitola |
|---|---|---|---|
| A | LLM modul `cdc_harness` | podle `zadani_llm_technicke.md` + změny z kap. 6 | 6 |
| B | Evaluace + baseline | CLI nad labely | 7 |
| C | Backend API | REST, auth, role, joby, review | 8 |
| D | Import a analýza na pozadí | upload XML → parser → analýza | 8.5 |
| E | Frontend | webová responzivní aplikace | 9 |
| F | Infrastruktura | docker compose, seed demo dat | 10 |
| G | Testy | unit, integrační, e2e smoke | 11 |

---

## 2. Technologický stack (rozhodnuto, lze změnit v `DECISIONS.md`)

| Oblast | Volba | Důvod |
|---|---|---|
| Backend + LLM modul | **Python 3.11+, FastAPI, Pydantic v2** | LLM modul je v Pythonu, jeden jazyk |
| LLM klient | `openai` SDK proti OpenAI-kompatibilnímu API | přepnutí na lokální model = konfigurace |
| Embeddingy | `sentence-transformers` lokálně, nebo embedding model z brány UK (konfigurace) | |
| Úložiště klinických dat | **InterSystems IRIS for Health** (FHIR R4 server) | výzva InterSystems |
| Úložiště aplikačních dat | IRIS SQL (schéma `app`) | jedna databáze; v testech SQLite přes stejné rozhraní |
| Vector search | IRIS SQL `VECTOR` + `VECTOR_COSINE` | few-shot retrieval |
| Frontend | **React + TypeScript + Vite + Tailwind CSS**, React Query, React Router | rychlý vývoj, responzivita |
| Desktop + mobil | **jedna responzivní webová aplikace** (případně PWA) | žádné dvě aplikace |
| Auth | jednoduchý login (seedovaní uživatelé), JWT | demo, žádné SSO |
| Běh | `docker compose` | jeden příkaz pro celé demo |
| Přístup k datům | **vrstva repository** (`FhirRepository`, `AppRepository`, `VectorIndex`) se dvěma implementacemi: `InMemory*` (testy, vývoj bez IRIS) a `Iris*` (běh) | testy bez IRIS, výměna úložiště konfigurací |

Volba implementace přes `STORAGE_BACKEND=memory|iris` v `.env`. Veškerý kód mimo `storage/` pracuje jen s rozhraními.

### 2.1 Struktura repozitáře

```
/documentation/AGENTS.md    vstupní bod pro agenta
/README.md
/documentation/             zadání, návrh UI, DECISIONS.md, PROGRESS.md
/dataset/synthetic/         500 vstupních XML (SYN-0001 … SYN-0500), už v repozitáři, neměnit
/dataset/labels.csv         labely k nim (viz 3.1), už v repozitáři, neměnit
/data/imports/              importované originály (gitignore)
/backend/
  app/                      FastAPI (api/, auth/, services/, jobs/)
  cdc_harness/              LLM modul (prep/, fewshot/, extract/, citations/, rules/, aggregate/, medication/, eval/, llm_client.py, labels.py)
  storage/                  rozhraní + memory/ + iris/
  prompts/                  extract_v1.md, medication_v1.md, baseline_v1.md
  rules/                    cdc_v1.yaml
  tests/                    unit/, integration/, api/, fixtures/ (bundle, llm/, embeddings/)
  config.yaml
/frontend/
  src/ (api/, hooks/, components/, pages/, theme/)
  public/logo.svg           dodá tým
  tests/ (vitest), e2e/ (playwright)
/scripts/                   seed_demo.py, iris_setup …
/docker-compose.yml
/Makefile
/.env.example
```

---

## 3. Vstupní data a rozhraní s parserem (kolega)

Parser XML → FHIR **neimplementuj**. Implementuj jen:

1. **Rozhraní** `ingest.parse_xml(path) -> FhirBundle`, které volá kolegův parser (Python funkce nebo HTTP endpoint, podle dohody, zapiš do `DECISIONS.md`).
2. **Ruční fixture** `tests/fixtures/SYN-0001.bundle.json`: FHIR Bundle vytvořený z `dataset/synthetic/SYN-0001_documents_content.xml` přesně podle kontraktu níže. Slouží k testům, dokud parser není hotový.

Kontrakt (podrobně `zadani_llm_technicke.md` kap. 3):

| FHIR zdroj | Obsah |
|---|---|
| `Patient` | identifikátor případu (`SYN-0001`), v demo datech smyšlené jméno, datum narození, pohlaví, RČ, telefon |
| `Encounter` | hospitalizace: `period` (příjem–propuštění), důvod přijetí + diagnóza (`reasonCode`), okno případu v extension |
| `Procedure` | operace: název, `performedPeriod`, vazba na `Encounter` |
| `Condition` | diagnóza (ICD-10, např. C25.0) |
| `DocumentReference` | 1 dokument = 1 zdroj, `type.text` = `TypDokumentu`, `date`, text **beze změn** v `content.attachment`, relativní čas (`D+5 05:43`) v extension, dokumenty bez textu uloženy taky |
| `MedicationRequest` | z `RCP.Lek` (ATC, název, dávkování) |
| `Consent` | volitelně (demo seed), pro tlačítko „Udělené souhlasy“ |

Relativní časy: kotva `D+0` = `2000-01-01`. Den relativně k operaci se v aplikaci **vždy zobrazuje jako `D-3`, `D0`, `D+5`**.

### 3.1 Data dostupná v repozitáři

| Co | Kde | Stav |
|---|---|---|
| Případy (vstupní XML) | `dataset/synthetic/SYN-0001_documents_content.xml` … `SYN-0500_documents_content.xml` | **v repozitáři**, 500 syntetických případů ve formátu skutečných dat, každý s právě jednou `<Operation>`. Neměnit. `SYN-0001` je hlavní případ pro fixtures a testy |
| Labely | `dataset/labels.csv` | **v repozitáři**, 1 řádek na případ, napojení 1:1 na XML přes `pseudonym`. Formát viz níže |
| FHIR fixture | `backend/tests/fixtures/SYN-0001.bundle.json` | agent vytvoří ručně z XML podle kontraktu výše (dokud nebude parser) |
| Další XML pro testy | `backend/tests/fixtures/` | jen pokud test potřebuje situaci, která v `dataset/` není. Prefix `SYN-DEMO-xxx`, aby se nepletly s datasetem |
| Dataset FN Brno | mimo repozitář, cesta v `.env` (`DATASET_DIR`) | dodá tým, agent ho nemá a nesmí předpokládat |

Formát `dataset/labels.csv`: UTF-8, oddělovač `;`, konce řádků CRLF, hlavička:

| Sloupec | Význam |
|---|---|
| `pseudonym` | ID případu (`SYN-0001`), shodné s názvem XML souboru |
| `operation` | pořadí operace (v datasetu vždy `1`) |
| `dindo_clavien` | stupeň jako číslo: `0` = bez komplikací, `1` = I, `2` = II, `3` = IIIa, `4` = IIIb, `5` = IVa, `6` = IVb, `7` = V |
| `grade` | stupeň textově (`0`, `I`, `II`, `IIIa`, `IIIb`, `IVa`, `IVb`, `V`); `0` normalizovat na `none` |
| `dindo_clavien_raw` | stupeň + volný popis komplikace a léčby (např. „IVa - akutní renální selhání, překlad na ORIM, CVVHDF“), u `0` text „bez komplikací“ |
| `_sex`, `_age_at_op` | pohlaví a věk při operaci (pomocné, ne pro klasifikaci) |

Rozložení tříd: `0` 288, I 75, II 55, IIIa 30, IIIb 25, IVa 15, IVb 10, V 2. **Sloupec `split` v souboru není** – rozdělení na train/test vytvoří agent (kap. 7).

Syntetická XML musí přesně dodržet strukturu skutečného (`PatientDocuments/Operation/Document/Metadata/Content`, relativní časy, typy dokumentů, prázdné dokumenty s `<Note>`), aby testovala stejný kód.

---

## 4. Role a oprávnění

| Role | Vidí | Smí |
|---|---|---|
| **Lékař** | všechny pacienty, všechny výsledky včetně suspektních | hledat, přidat/odebrat pacienta v „Moji pacienti“, potvrdit/zamítnout suspektní komplikaci, změnit stupeň, spustit analýzu znovu, importovat XML |
| **Personál** | všechny pacienty a výsledky | jen číst (žádné akce review, žádné „Moji pacienti“) |
| **Pacient** | jen sebe; jen komplikace **potvrzené lékařem**; dokumenty a farmakoterapii | jen číst |
| **Admin** (pro demo) | vše | import XML, správa uživatelů (stačí seed) |

Kontrola oprávnění **vždy na backendu**, frontend jen skrývá ovládací prvky.

---

## 5. Doménový model výsledků (zobrazovaný v UI)

### 5.1 Komplikace (z pohledu UI)

| Pole | Popis |
|---|---|
| `id` | |
| `day` | den relativně k operaci (`D+2`) |
| `complication_quotes[]` | **doslovné** citace popisu komplikace z textu (ne parafráze) |
| `intervention_quotes[]` | **doslovné** citace intervence/léčby z textu |
| `cdc_grade` | stupeň CDC komplikace (`I…V`, případně množina kandidátů) |
| `certainty` | `certain` (červená) / `suspected` (žlutá) |
| `status` | `ai_certain` · `ai_suspected` · `confirmed` (lékař potvrdil) · `rejected` (lékař zamítl) · `regraded` (lékař změnil stupeň) |
| `citations[]` | odkazy do dokumentů (dokument, offsety) pro zvýraznění |
| `history[]` | auditní záznamy (kdo, kdy, akce, důvod) |

Zobrazení podle stavu:

| Stav | Barva | Text v buňce CDC |
|---|---|---|
| `ai_certain` | červená | `IIIa` |
| `ai_suspected` | žlutá | `Suspektní komplikace (II)` (u množiny `Suspektní komplikace (IIIa/IIIb)`) |
| `confirmed` | červená + ikona „potvrzeno lékařem“ | `IIIa` |
| `regraded` | červená + ikona | nový stupeň (původní v historii) |
| `rejected` | **nezobrazuje se** v přehledech; zůstává v historii a v detailu „Zamítnuté návrhy“ (sbalené) | — |

**Pacient bez komplikací:** pokud po odečtení zamítnutých nezůstane žádná komplikace (a analýza doběhla), zobraz zelené pole s fajfkou a textem „Bez komplikací“. Pokud analýza neproběhla nebo selhala, zobraz šedé pole „Analýza nedostupná“ / „Analýza probíhá“. **Nikdy** v těchto případech nezobrazuj „Bez komplikací“.

### 5.2 Celkový stupeň pacienta

Maximum CDC přes nezamítnuté komplikace. Zobrazit v hlavičce pacienta jako malý štítek (např. „Clavien–Dindo: IIIa“). Pokud zbývá suspektní komplikace, která by stupeň zvýšila, štítek je žlutý s textem „IIIa, suspektně IIIb“.

### 5.3 Perioperační komplikace

Události během operace (krvácení, poranění orgánu, peroperační transfuze…) **nejsou** pooperační komplikace dle CDC a nehodnotí se stupněm. Zobrazují se jen u dne operace (kap. 9.5), s doslovnými citacemi. Pokud text uvádí „peroperačně bez komplikací“, zobraz tuto citaci.

---

## 6. LLM modul – implementace a změny oproti `zadani_llm_technicke.md`

Implementuj modul `cdc_harness` podle `zadani_llm_technicke.md`. **Následující změny mají přednost.**

### 6.1 Jistota na úrovni komplikace

- Komplikace z N běhů se párují: stejný `onset_day` (±1) **a** alespoň jeden společný citovaný segment. Jinak podobnost popisu (`rapidfuzz.token_set_ratio` ≥ 80).
- `support` = podíl platných běhů, ve kterých se komplikace objevila.
- `certainty = certain` pokud `support ≥ 0.8` **a** všechny citace určující stupeň jsou ověřené **a** stupeň je jednoprvková množina. Jinak `suspected`. Prahy v konfiguraci, kalibrují se na test splitu.
- Komplikace se `support < 0.4` se nezobrazí jako komplikace. Uloží se do výsledku jako `low_support` (pro evaluaci a ladění).

### 6.2 Doslovné citace pro tabulku

Do UI jdou jako text komplikace a intervence **ověřené citace** (`quote_verbatim` = výřez z originálu), ne pole `description`. `description` slouží jen pro interní párování a logy.

### 6.3 Perioperační události (nové pole extrakce)

Do výstupního schématu extrakce přidej:

```json
"intraoperative": {
  "no_complications_stated": { "segment_id": "D13:L3", "quote": "peroperačně bez komplikací" },
  "events": [
    { "description": "peroperační transfuze", "segment_id": "D22:L9", "quote": "Peroperačně podána 1 TU erymasy" }
  ]
}
```

Citace se ověřují stejně (kap. 7 tech. zadání). Do výpočtu CDC nevstupují.

### 6.4 Extrakce farmakoterapie (nové samostatné volání)

Samostatný krok `medication_extraction` (jedno volání, temperature 0, samostatný prompt `prompts/medication_v1.md`).

**Zdroje:**
1. **Deterministicky:** `MedicationRequest` z `RCP.Lek` (ATC kód, název, dávkování) → fáze `propouštěcí`.
2. **LLM z textu:** léky zmíněné v dokumentech (např. „FA: Controloc 20 mg 1-0-0“, „ATB profylaxe: cefazolin 2 g i.v.“, „antiemetika (Degan, Torecan)“), alergie („Alergie: PNC - exantém“), nežádoucí účinky léků.

**Schéma výstupu LLM:**

```json
{
  "medications": [
    { "name": "cefazolin", "dose": "2 g i.v.", "phase": "perioperative",
      "category": "antibiotic", "atc_guess": "J01DB04",
      "segment_id": "D13:L27", "quote": "ATB profylaxe: cefazolin 2 g i.v. při úvodu, opakováno po 4 h." }
  ],
  "allergies": [
    { "substance": "PNC", "reaction": "exantém", "segment_id": "D07:L4", "quote": "Alergie: PNC - exantém" }
  ],
  "adverse_effects": [
    { "drug": "...", "effect": "...", "segment_id": "...", "quote": "..." }
  ]
}
```

- `phase`: `preoperative` (chronická medikace a léky před operací) · `perioperative` (den operace, během operace) · `postoperative` · `discharge`.
- `category`: `chemotherapy` · `antibiotic` · `antiplatelet` · `anticoagulant` · `thrombolytic` · `analgesic` · `other`.
- **Kategorie podle ATC (deterministicky, má přednost před odhadem LLM):** `L01*` chemoterapie · `J01*` antibiotika · `B01AC*` antiagregancia · `B01AA*`, `B01AB*`, `B01AE*`, `B01AF*` antikoagulancia · `B01AD*` trombolytika · `N02*` analgetika. `atc_guess` z LLM se označí jako odhad.
- Všechny položky z textu musí mít ověřenou citaci. Neověřené se zahodí a zalogují.

### 6.5 Souhrn dne pro časovou osu (P2, volitelné)

- **P1 (povinné):** řádek dne na časové ose = typy dokumentů daného dne (např. „Epikríza · RTG nález“) a u dnů s komplikací doslovná citace komplikace.
- **P2:** krátký souhrn dne (max. 15 slov) z LLM, označený ikonou „AI souhrn“. Souhrn **nesmí** obsahovat diagnózy ani komplikace, které nejsou v extrakci (kontrola: pokud souhrn obsahuje slova jako „komplikace“, „infekce“, „leak“ a den nemá komplikaci, použij P1).

### 6.6 Klient LLM a testovatelnost

- Konfigurace výchozí pro vývoj: brána UK `https://litellm.hpc.cuni.cz/v1`, model z konfigurace (kandidáti `gpt-oss-120b-local`, `qwen3.8-27b`; výběr podle evaluace), klíč v `LLM_API_KEY`.
- `FakeLLMClient`: vrací odpovědi z `tests/fixtures/llm/<case_id>/<step>_<run>.json` (step = `extract`, `medication`, `baseline`, `day_summary`). Párování podle případu a kroku, ne podle hashe promptu, aby úprava promptu nerozbila testy. Všechny testy pipeline běží s ním.
- **Ruční fixtures:** dokud tým nedodá klíč, agent fixtures **vyrobí ručně** jako věrohodný výstup modelu podle schématu, s citacemi, které v textu skutečně existují (segment ID a doslovný text). Pro `SYN-0001` minimálně:
  - 5 běhů extrakce: komplikace D+5 (nauzea, zvracení, znovuzavedení NGS, antiemetika) ve 4 bězích, v 1 běhu chybí (test párování a `support`),
  - 1 běh s neexistující citací (test `CITATION_NOT_FOUND`),
  - 1 běh s nevalidním JSON (test retry a `INVALID_LLM_OUTPUT`),
  - perioperační: citace „peroperačně bez komplikací“ a „Peroperačně podána 1 TU erymasy“,
  - farmakoterapie: Controloc (předoperačně), cefazolin (perioperačně), Degan/Torecan (pooperačně), alergie PNC – exantém.
  Ruční fixtures mají v souboru pole `"_synthetic": true`.
- Příkaz `cdc record-fixtures --case SYN-0001` nahraje skutečné odpovědi do `tests/fixtures/llm_recorded/` (spouští člověk s klíčem). Testy na ruční fixtures zůstanou.
- **`FakeEmbedder`:** deterministický embedding z hashe textu (např. 64 dimenzí). Testy nikdy nestahují embedding model.

### 6.7 Výsledek analýzy – rozšíření JSON

K JSON výsledku z tech. zadání (kap. 10.1) přidej:
- `complications[].certainty`, `complications[].support`, `complications[].status`, `complications[].complication_quotes`, `complications[].intervention_quotes`,
- `intraoperative` (kap. 6.3),
- `medication` (kap. 6.4),
- `day_summaries` (kap. 6.5, pokud P2).

FHIR mapování: farmakoterapie → `MedicationStatement` (kategorie, fáze v extension, citace v extension), alergie → `AllergyIntolerance`, nežádoucí účinky → `AdverseEvent`, perioperační události → `Procedure.complication` u operace (+ citace v extension). Stav komplikace a review → nová verze `Observation` + `Provenance` (tech. zadání kap. 10–11).

---

## 7. Evaluace a baseline

Implementuj podle `zadani_llm_technicke.md` kap. 12 a 14 (labely, metriky, CLI, splity). Doplnění:

- Metriky i pro jistotu komplikací: přesnost stupně pacienta zvlášť pro pacienty s pouze `certain` komplikacemi a pro pacienty se `suspected`.
- Report `report.md` musí obsahovat tabulku „baseline vs. aktuální běh“ (accuracy, macro-F1, F1 po třídách) – podklad pro prezentaci.
- Labely jsou v `dataset/labels.csv` (formát kap. 3.1). Loader izolovaný v `cdc_harness/labels.py`, cesta a názvy sloupců v `config.yaml`, aby šlo později načíst i labely FN Brno v jiném formátu.
- Splity: soubor neobsahuje `split`, agent vytvoří deterministické stratifikované rozdělení podle stupně (train 70 % / test 30 %, pevný seed v `config.yaml`), uloží ho do `dataset/splits.csv` (`pseudonym;split`) a zapíše do `DECISIONS.md`. `labels.csv` se nemění. Split `unseen` = data bez labelů (dataset FN Brno nebo data organizátorů), v repozitáři není.

---

## 8. Backend API

### 8.1 Obecně

- FastAPI, prefix `/api/v1`, OpenAPI schéma generované automaticky. **Frontend používá typy generované z OpenAPI** (`openapi-typescript`).
- Backend je jediný, kdo mluví s IRIS a s LLM modulem.
- Všechny odpovědi s pacientskými daty filtrované podle role (kap. 4).

### 8.2 Endpointy

| Metoda | Cesta | Popis | Role |
|---|---|---|---|
| POST | `/auth/login` | JWT | všichni |
| GET | `/me` | přihlášený uživatel (jméno, role) | všichni |
| GET | `/patients?q=` | vyhledávání podle jména, RČ, ID pacienta (diakritika-insensitive, prefix match) | lékař, personál |
| GET | `/me/favorites` | „Moji pacienti“ | lékař |
| PUT / DELETE | `/me/favorites/{patientId}` | přidat / odebrat hvězdičku | lékař |
| GET | `/patients/{id}` | hlavička: osobní údaje, důvod hospitalizace, diagnóza, celkový stupeň, alergie (badge) | podle role |
| GET | `/patients/{id}/consents` | udělené souhlasy | podle role |
| GET | `/patients/{id}/encounters` | seznam hospitalizací (aktuální + předchozí) | podle role |
| GET | `/encounters/{id}/complications` | tabulka komplikací (kap. 5.1), stav analýzy | podle role |
| GET | `/encounters/{id}/timeline` | dny s příznaky (příjem, operace, propuštění, komplikace, sousední den), souhrny | podle role |
| GET | `/encounters/{id}/days/{day}` | plné texty dokumentů dne + zvýraznění (offsety, barva) | podle role |
| GET | `/encounters/{id}/operation` | operační protokol + perioperační události | podle role |
| GET | `/encounters/{id}/medication` | farmakoterapie (kap. 9.4) | podle role |
| GET | `/documents/{id}` | plný text dokumentu + citace v něm | podle role |
| POST | `/complications/{id}/confirm` | potvrzení suspektní komplikace | lékař |
| POST | `/complications/{id}/reject` | zamítnutí (povinný důvod: kód + text) | lékař |
| POST | `/complications/{id}/regrade` | změna stupně (nový stupeň + povinný důvod) | lékař |
| POST | `/complications/{id}/undo` | vrácení poslední akce lékaře (do 10 min, nová verze) | lékař |
| POST | `/encounters/{id}/analyses` | spustit (znovu) analýzu | lékař |
| GET | `/analyses/{id}` | stav jobu (`queued/running/done/failed`) + výsledek | lékař, personál |
| POST | `/imports` | upload XML souboru(ů) | admin, lékař |
| GET | `/imports/{id}` | stav importu | admin, lékař |

Kódy důvodů zamítnutí/změny: `not_a_complication`, `planned_care`, `wrong_day`, `wrong_severity`, `missed_information`, `other`.

### 8.3 Aplikační data (IRIS SQL, schéma `app`)

`users(id, login, password_hash, display_name, role, patient_id NULL)`, `favorites(user_id, patient_id, created_at)`, `analysis_jobs(id, encounter_id, status, started_at, finished_at, error, result_ref)`, `imports(id, filename, status, error, created_at)`, `review_actions(id, complication_id, user_id, action, reason_code, reason_text, created_at)` (zrcadlo FHIR `Provenance` pro rychlé dotazy).

### 8.4 Výkon

- Endpoint `/encounters/{id}/complications` musí odpovědět < 500 ms (čte uložený výsledek, nikdy nespouští LLM).
- Výsledky analýzy se ukládají do FHIR a cachují v paměti backendu podle verze.

### 8.5 Import a analýza na pozadí

1. `POST /imports` uloží XML (originál se uchová v adresáři `data/imports/`, nikdy se nemění).
2. Worker zavolá parser → FHIR Bundle → uloží do IRIS.
3. Pro každý `Encounter` vytvoří `analysis_job` a spustí pipeline (kap. 6) + extrakci farmakoterapie.
4. Stav jobu se dá číst. Při chybě `failed` + chybová zpráva, UI zobrazí „Analýza selhala“ a tlačítko „Spustit znovu“.
5. Implementace: jednoduchá fronta v procesu (`asyncio` + `ThreadPoolExecutor`, max. paralelita z konfigurace, výchozí 2). Žádný Celery/Redis.

---

## 9. Frontend

### 9.1 Architektura (kvůli tomu, že UI se bude měnit)

- `src/api/` – generovaný klient a typy z OpenAPI.
- `src/hooks/` – React Query hooky (`usePatient`, `useComplications`, `useTimeline`, …). **Veškerá data a mutace jen přes hooky.**
- `src/components/` – čistě prezentační komponenty (props in, události out), bez volání API.
- `src/pages/` – skládání komponent.
- `src/theme/` – barvy a tokeny (Tailwind config): `complication-certain` (červená), `complication-suspected` (žlutá), `no-complication` (zelená), primární tmavě modrá. Barvy se mění **jen tady**.
- Storybook nebo stránka `/dev/components` s ukázkami komponent na mock datech (P2).

### 9.2 Rozložení (předběžné, podle `documentation/UI_predbezny_navrh.png`)

**Horní lišta:** vlevo logo FN Brno (`/logo.svg`), vpravo ikona uživatele a jméno přihlášeného lékaře, rozbalovací menu (Odhlásit).

**Levá lišta:**
- vyhledávací pole „Vyhledat pacienta (jméno, RČ nebo ID)“, výsledky se zobrazí pod polem, každý výsledek s hvězdičkou pro přidání,
- sekce „Moji pacienti (počet)“: seznam (jméno, RČ), u každého vyplněná hvězdička, kliknutím na ni se pacient odebere (s možností vrátit přes toast „Vrátit“),
- aktivní pacient zvýrazněný.
- Personál: bez sekce „Moji pacienti“ a bez hvězdiček. Pacient: levá lišta se nezobrazuje.

**Hlavní část – detail pacienta (shora dolů):**

1. **Hlavička pacienta:** jméno (velké), datum narození a věk, pohlaví, RČ, ID pacienta, telefon, tlačítko „Udělené souhlasy“ (otevře modální okno se seznamem souhlasů: název, datum, stav; prázdný stav „Žádné záznamy o souhlasech“). Badge alergií (červeně, pokud existují). Štítek celkového stupně CDC (kap. 5.2).
2. **Důvod hospitalizace:** ikona lůžka, text „Důvod hospitalizace:“, důvod přijetí vč. diagnózy a kódu (např. „Adenokarcinom hlavy pankreatu (C25.0) – plánovaná pylorus šetřící pankreatoduodenektomie“).
3. **Upozornění – tabulka komplikací:** ikona vykřičníku v trojúhelníku, tabulka se sloupci **Den · Komplikace (přesná citace) · Intervence (přesná citace) · Clavien–Dindo klasifikace**. Řádky podle kap. 5.1 (červené / žluté). Seřazeno podle dne vzestupně. Kliknutí na citaci otevře příslušný den na časové ose se zvýrazněným textem. U žlutých řádků tlačítka **Potvrdit** a **Zamítnout** (jen lékař). Menu „⋯“ → „Změnit stupeň“, „Historie“. Bez komplikací → zelené pole „✓ Bez komplikací“.
4. **Farmakoterapie:** ikona léku, nadpis, krátký popis, šipka → otevře stránku farmakoterapie (kap. 9.4).
5. **Současná hospitalizace:** svislá časová osa (kap. 9.5).
6. **Předchozí hospitalizace (počet):** sbalovací seznam ostatních `Encounter` pacienta. Každá položka (období, důvod, celkový stupeň) se po rozkliknutí zobrazí stejně jako současná hospitalizace (tabulka komplikací + časová osa). Prázdný stav: „Žádné předchozí hospitalizace v systému“.

**Responzivita (mobil < 768 px):** levá lišta jako vysouvací panel (hamburger), tabulka komplikací jako karty (Den + stupeň v záhlaví, citace pod sebou), časová osa jednosloupcová.

### 9.3 Interakce s komplikacemi

| Akce | Kdo | Chování |
|---|---|---|
| Potvrdit (žlutá) | lékař | řádek zčervená, ikona „potvrzeno“, toast s „Vrátit“ |
| Zamítnout (žlutá i červená) | lékař | modální okno s důvodem (kód + volitelný text), řádek zmizí z přehledu, je v „Zamítnuté návrhy“ (sbalené pod tabulkou) |
| Změnit stupeň | lékař | výběr stupně + povinný důvod |
| Historie | všichni kromě pacienta | seznam verzí: AI návrh (model, verze promptu, datum), akce lékařů |

Optimistické aktualizace přes React Query s rollbackem při chybě.

### 9.4 Stránka Farmakoterapie

- Nahoře **upozornění na alergie** (červený panel) a **nežádoucí účinky** (oranžový panel), každá položka s citací (kliknutím otevře dokument).
- Tři sekce podle fáze: **Předoperační** · **Perioperační (D0)** · **Pooperační**, plus **Propouštěcí medikace**.
- V každé sekci skupiny podle kategorie v pořadí: Chemoterapie · Antibiotika · Antiagregancia · Antikoagulancia · Trombolytika · Analgetika · Ostatní. Prázdné skupiny skrýt, u sledovaných kategorií zobrazit „nezaznamenáno“.
- Položka: název, dávka, den(dny), zdroj (citace nebo „eRecept“), ATC (s příznakem „odhad“, pokud z LLM).
- Filtr „jen sledované kategorie“ (výchozí zapnuto).

### 9.5 Časová osa „Současná hospitalizace“

- Nadpis „Současná hospitalizace“ + období (příjem – propuštění / „dosud“).
- **Svislá osa, nejnovější den nahoře.**
- Řádek dne: štítek dne (`D+5`, `D0`, `D-2`), ikona typu dne, text: typ dne + souhrn (kap. 6.5).
- **Vždy zvýrazněné dny:** den příjmu (ikona lůžka), den operace (ikona nástrojů), den propuštění (ikona dveří), dny komplikací (červeně / žlutě podle nejzávažnější komplikace dne, s textem „Komplikace – <citace>“ / „Suspektní komplikace – <citace>“).
- **Sousední dny** (±1) dnů s komplikací se zobrazují vždy, i bez komplikace.
- **Sbalování:** pokud má hospitalizace víc než 10 dnů, ostatní dny bez událostí se sbalí do řádku „… N dní bez komplikací (D+a až D+b)“, rozkliknutím se zobrazí.
- **Ambulantní a jiné záznamy před příjmem** (např. komise D-24) jsou ve sbaleném bloku „Před přijetím“ na konci osy. Záznamy po propuštění v okně případu (kontrola D+21) ve sbaleném bloku „Po propuštění“ nahoře.
- **Rozkliknutí dne:** zobrazí **celé texty všech dokumentů dne** (název typu dokumentu, čas, text se zachovaným formátováním a řádky). Citace komplikací zvýrazněné podkladem (červená / žlutá), citace intervencí podtržené. Pokud je den komplikace, nad dokumenty je stejná karta komplikace jako v tabulce upozornění, včetně tlačítek Potvrdit / Zamítnout.
- **Den operace:** navíc karta „Operační protokol“ (plný text) a karta „Perioperační komplikace“ (kap. 5.3) s citacemi, nebo „Bez perioperačních komplikací“ s citací.
- Při otevření z tabulky komplikací: osa se odroluje na den, rozbalí ho a odroluje na první zvýrazněnou citaci.

### 9.6 Stavy a chyby

Každá sekce má stavy: načítání (skeleton), prázdný stav, chyba (s tlačítkem „Zkusit znovu“), analýza probíhá (spinner + text „AI analýza probíhá…“).

### 9.7 Přístupnost

Barva nesmí být jediný nositel informace: u žlutých řádků vždy text „Suspektní“, u červených ikona vykřičníku. Kontrast WCAG AA.

---

## 10. Infrastruktura a demo

- `docker-compose.yml`: `iris` (image `intersystems/irishealth-community`, FHIR endpoint nakonfigurovaný při startu), `backend`, `frontend` (Vite build za nginx), volitelně `embeddings` pokud lokálně.
- **IRIS FHIR server nerozjížděj od nuly.** Vyjdi z oficiálního **FHIR AI Hackathon Kit** od InterSystems (`https://github.com/intersystems-community/FHIR-AI-Hackathon-Kit`): převezmi z něj docker konfiguraci a inicializaci FHIR endpointu a zdroj zapiš do `DECISIONS.md`. Postup ověř podle dokumentace kitu (README, tutoriály), nespoléhej na odhad.
- Ověření: `scripts/iris_check.py` zapíše a přečte testovací `Patient` přes FHIR REST a vytvoří a dotáže tabulku s `VECTOR` sloupcem. Výsledek do `PROGRESS.md`.
- **Pokud se IRIS nepodaří rozjet do rozumné doby** (cca 2 hodiny práce), zapiš problém do `PROGRESS.md`, přepni výchozí `STORAGE_BACKEND=memory` a pokračuj. Celá aplikace musí fungovat i s in-memory úložištěm (pro demo nouzově s perzistencí do JSON souborů v `data/store/`).
- `make up` / `make seed` / `make test` / `make eval`.
- **Seed demo dat** (`scripts/seed_demo.py`):
  - uživatelé: 2 lékaři, 1 personál, 1 pacient, 1 admin (hesla v `.env.example`),
  - 7+ pacientů se smyšlenými osobními údaji, napojených na případy z datasetu (pseudonym `SYN-xxxx` zůstává jako ID případu),
  - aspoň 1 pacient s červenou, 1 se žlutou, 1 bez komplikací, 1 s předchozí hospitalizací, 1 s alergií,
  - výsledky analýz buď ze skutečného běhu, nebo z uložených fixtures (aby demo fungovalo i bez přístupu k LLM).
- `README.md`: jak spustit, jak nastavit klíč k LLM bráně, jak importovat XML, jak pustit evaluaci.

---

## 11. Testy

### 11.1 Běh testů bez závislostí

- `make test` = výchozí sada: **bez IRIS, bez sítě, bez stahování modelů** (`STORAGE_BACKEND=memory`, `FakeLLMClient`, `FakeEmbedder`). Musí projít na čistém stroji s Pythonem a Node.
- `make test-iris` = testy `Iris*` implementací (pytest marker `iris`), jen když běží IRIS.
- `make test-e2e` = Playwright proti běžící aplikaci (in-memory backend + seed).
- Rozhraní `FhirRepository`, `AppRepository`, `VectorIndex` mají **sdílenou sadu kontraktních testů**, která běží proti oběma implementacím. Tím je zaručeno, že se chovají stejně.

### 11.2 Sady testů

| Úroveň | Co |
|---|---|
| Unit (pytest) | segmentace a mapa offsetů, ověření citací (exact/normalized/fuzzy), pravidla CDC, párování komplikací a výpočet jistoty, ATC kategorie, filtrování podle role |
| Integrační | pipeline na `SYN-0001` s `FakeLLMClient` → validní výsledek, citace ukazují na správný text v originále |
| API | všechny endpointy, oprávnění (personál nesmí potvrdit, pacient nevidí suspektní) |
| Frontend (Vitest + Testing Library) | tabulka komplikací (barvy, texty, prázdný stav), časová osa (pořadí, zvýraznění, sbalování) |
| E2E smoke (Playwright) | login lékaře → vyhledání pacienta → hvězdička → detail → klik na citaci → zvýraznění v dokumentu → potvrzení suspektní komplikace |

Test, který hlídá kritickou vlastnost: **pro každou citaci platí `content[start:end] == quote_verbatim`.**

---

## 12. Mimo rozsah (teď neimplementovat)

- Parser XML → FHIR (kolega).
- Real-time alerty (bonus ze zadání výzvy), multi-model ensemble, SSO, notifikace, editace dokumentů, export do PDF.
- Finální vizuální design (bude se měnit).

---

## 13. Milníky

| # | Milník | Hotovo, když |
|---|---|---|
| M1 | Kostra repozitáře (kap. 2.1), `AGENTS.md`, `Makefile`, rozhraní `storage/` s in-memory implementací, CI s testy | `make test` projde na čistém stroji, `documentation/PROGRESS.md` existuje |
| M2 | Fixture `SYN-0001.bundle.json` (kap. 3.1) + čtecí API (pacient, hospitalizace, dokumenty, dny) nad in-memory úložištěm | API testy prochází nad in-memory |
| M2b | IRIS: docker compose podle FHIR AI Hackathon Kit, `Iris*` implementace, `iris_check.py` | kontraktní testy prochází i proti IRIS (`make test-iris`). Při neúspěchu viz kap. 10, nebrání pokračování |
| M3 | Načtení labelů z `dataset/labels.csv` + splity (kap. 7) + evaluace + zero-shot baseline (`cdc baseline`, `cdc eval`) | `cdc labels-stats` vypíše rozložení tříd po splitech; `cdc eval` s fake klientem vyrobí všechny výstupy z tech. zadání kap. 12.3 nad případy z `dataset/`. Skutečný běh spouští člověk |
| M4 | LLM pipeline (kap. 6 + tech. zadání): segmentace, extrakce, ověření citací, pravidla, agregace, jistota komplikací | výsledek pro `SYN-0001` s ručními fixtures odpovídá očekávání z kap. 6.6, test `content[start:end] == quote` |
| M5 | Few-shot přes Vector Search (`VectorIndex`, in-memory i IRIS) | `cdc index-train` naplní index (s `FakeEmbedder` v testech), ablace s/bez few-shot v reportu |
| M6 | Backend: auth, role, oblíbení, komplikace, review akce, joby, import | API testy včetně oprávnění |
| M7 | Frontend: layout, vyhledávání, Moji pacienti, hlavička, tabulka komplikací, review akce | e2e smoke do kroku „potvrzení“ |
| M8 | Frontend: časová osa se zvýrazněním citací, den operace, předchozí hospitalizace | e2e smoke celý |
| M9 | Farmakoterapie (extrakce + stránka) | stránka zobrazí data `SYN-0001` (cefazolin perioperačně, Controloc předoperačně, alergie PNC) |
| M10 | Seed demo dat, README, ladění responzivity | `make up && make seed` → funkční demo na desktopu i mobilu |

Paralelizace pro tým: M3–M5 (LLM) a M6–M8 (aplikace) jdou souběžně. Aplikace do té doby pracuje s výsledky z fixtures.

**Doporučené kontrolní body pro člověka:** po M2b (běží IRIS?), po M4 (dává výstup pipeline smysl na skutečném modelu?), po M8 (odpovídá UI představě?).

### 13.1 Hlášení pokroku – `documentation/PROGRESS.md`

Po každém milníku (i neúspěšném) přidej sekci:

```markdown
## M4 – LLM pipeline — HOTOVO | ČÁSTEČNĚ | BLOKOVÁNO  (datum)
- Hotovo: …
- Nefunguje / obejito: …
- Syntetické náhrady použité: …
- Otázky pro tým: …
- Jak ověřit: příkazy
```

Na začátek souboru drž krátké shrnutí: aktuální milník, co blokuje, co potřebuje tým dodat (klíč, parser).

---

## 14. Otevřené body

1. Labely k datasetu FN Brno a k unseen: budou ve stejném formátu jako `dataset/labels.csv`? (Formát labelů k `dataset/` je známý, kap. 3.1.)
2. Rozhraní kolegova parseru (Python funkce vs. HTTP) a termín.
3. Výběr modelu na bráně UK a smí-li se tam posílat data FN Brno (ověřit u organizátorů).
4. Zdroj dat pro „Udělené souhlasy“ a „Předchozí hospitalizace“ (v ukázkovém XML nejsou, demo je seeduje).
5. Finální návrh UI (tento dokument popisuje předběžný stav).
6. Kvalitu klasifikace testy neověří. Prompt a pravidla CDC ladí tým se skutečným modelem a labely (tech. zadání kap. 14.4).
