# AGENTS.md – vstupní bod pro kódovací agenty

Projekt: webová aplikace pro lékaře, která z hospitalizační dokumentace (FHIR v InterSystems IRIS) pomocí LLM najde pooperační komplikace, ohodnotí je na škále Clavien–Dindo, doloží je doslovnými citacemi a nechá je lékaře potvrdit nebo zamítnout. Hackathon Hack jak Brno 2026.

## Co číst (v tomto pořadí)

1. `documentation/plan_implementace/zadani_cely_projekt.md` – **hlavní zadání** (architektura, API, UI, milníky). Při rozporu má přednost.
2. `documentation/plan_implementace/zadani_llm_technicke.md` – detail LLM modulu (pipeline, JSON schémata, pravidla CDC, evaluace).
3. `documentation/zadani.md` – zadání výzvy (kontext, škála Clavien–Dindo).
4. `documentation/UI_predbezny_navrh.png` – předběžný návrh UI.
5. `dataset/` – 500 vstupních XML (`dataset/synthetic/`) a labely (`dataset/labels.csv`), formát v hlavním zadání kap. 3.1.
6. `documentation/PROGRESS.md` a `documentation/DECISIONS.md` – aktuální stav a už přijatá rozhodnutí.
7. `documentation/llm_modul.md` – jak funguje a jak se ladí LLM modul `backend/cdc_harness`.

## Kde co je

| Co | Kde |
|---|---|
| Parser XML → FHIR (kolega) | `src/xml_parser/`, testy `tests/` |
| LLM modul | `backend/cdc_harness/`, prompty `backend/prompts/`, pravidla `backend/rules/`, konfigurace `backend/config.yaml` |
| Backend API | `backend/app/` (FastAPI), úložiště `backend/storage/` (`memory`, `iris`) |
| Testy backendu | `backend/tests/` (unit, integration, api), fixtures `backend/tests/fixtures/` (syntetické LLM odpovědi `llm/`, `llm_demo/`) |
| Frontend | `frontend/src/` – `core/` (platformně nezávislé, sdílené s budoucí mobilní aplikací), `hooks/`, `components/`, `pages/`, `theme/`; testy `frontend/tests/`, e2e `frontend/e2e/` |
| Skripty | `scripts/` (seed demo dat, demo fixtures, export OpenAPI, IRIS check) |

## Postup

- Pracuj po milnících z `documentation/plan_implementace/zadani_cely_projekt.md` kap. 13, v pořadí. Milník je hotový, až když projdou jeho akceptační kritéria a `make test`.
- Po každém milníku aktualizuj `documentation/PROGRESS.md` (formát v kap. 13.1).
- Nejasnost → zvol jednodušší variantu, zapiš do `documentation/DECISIONS.md` (datum, rozhodnutí, důvod) a pokračuj.
- Blokuje tě něco (IRIS, chybějící data)? Zapiš do `documentation/PROGRESS.md`, použij náhradu (in-memory úložiště, syntetická data) a pokračuj dalším milníkem.

## Příkazy

```
make up          # docker compose (backend, frontend; IRIS jen s --profile iris)
make up-iris     # aplikace nad samostatným IRIS z `make docker-up`
make seed        # demo data
make seed-users  # jen demo účty (reální pacienti z IRIS FHIR)
make test        # výchozí testy – bez IRIS, sítě a stahování modelů
make test-iris   # testy proti IRIS (jen když běží)
make test-e2e    # Playwright
make eval        # evaluace (vyžaduje LLM klíč – spouští člověk)
make openapi     # po změně API: přegenerovat TS typy frontendu
```

## Nepřekročitelná pravidla

1. **Testy nikdy nevolají skutečné LLM, síť ani nestahují modely.** Používej `FakeLLMClient`, `FakeEmbedder`, `STORAGE_BACKEND=memory`.
2. **Originální text dokumentů se nikdy nemění.** Citace musí splňovat `content[start:end] == quote_verbatim`.
3. **Klinická data se nemažou.** Zamítnutí a opravy vznikají jako nové verze nebo záznamy.
4. **Žádné tajné klíče v repozitáři.** Jen `.env.example`.
5. **Dataset v `dataset/` se nemění** a negeneruje se místo něj vlastní. Splity se ukládají zvlášť do `dataset/splits.csv`. Demo kopie se smyšlenými identitami je zvlášť v `dataset_demo/` (`documentation/demo_dataset.md`).
6. **Další syntetická data** (testovací XML `SYN-DEMO-*`, ruční LLM fixtures) jsou vždy označená (`_synthetic: true`, prefix, název souboru) a nikdy se nevydávají za skutečná.
7. **Osobní údaje v demo datech jsou smyšlené**, rodná čísla s prefixem `99`. Výjimka: `dataset_demo/` má na přání týmu realisticky vypadající RČ (DECISIONS) – jen pro ukázky.
8. **Logo FN Brno používej jen z dodaného oficiálního souboru** `frontend/public/logo.png` (zdroj: `fnbrno.cz/ke-stazeni`); nekresli ho ani nestahuj z neoficiálních zdrojů. Použití se řídí podmínkami FN Brno (souhlas Centra komunikace a marketingu).
9. **UI je předběžné:** data a API volání jen v `src/hooks/`, komponenty čistě prezentační, barvy jen v `src/theme/`. `src/core/` nesmí používat DOM ani React (mobilní aplikace).
10. Jazyk UI čeština, kód a komentáře anglicky.

## Mimo rozsah

Parser XML → FHIR (dělá kolega – je v `src/xml_parser`, harness ho volá přes `cdc_harness.case.parse_xml`), real-time alerty, SSO, více modelů současně.
