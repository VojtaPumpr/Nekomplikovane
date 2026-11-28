# PROGRESS

**Aktuální stav (2026-11-27):** M1–M10 implementováno, `make test` prochází (parser 18, backend 59, frontend 16 testů), e2e smoke (Playwright, desktop + mobil) prochází, IRIS ověřena (FHIR REST, SQL `VECTOR`, kontraktní testy, celé demo nad IRIS).
**Blokuje:** skutečný běh LLM – v prostředí agenta není klíč a brána `litellm.hpc.cuni.cz` není dosažitelná. Kvalita klasifikace (accuracy, macro-F1 vs. baseline) proto zatím **není změřena**.
**Tým musí dodat / udělat:** `LLM_API_KEY` → `make index-train`, `make baseline`, `make eval`, `make ablation` (postup v `documentation/llm_modul.md`); ručně zkontrolovat výstupy na pár případech; `frontend/public/logo.svg`; rozhodnout, zda se smí na bránu UK posílat data FN Brno.

---

## Nalezené chyby a problémy (zapsáno průběžně)

| # | Co | Stav |
|---|---|---|
| 1 | **Data:** dokumenty dne operace mají čas před `op_start` (např. epikríza D+0 05:56 popisuje stav po operaci, která začala v 08:00; `OPE.Protokol` začíná 07:00, `op_start` 08:00). | obejito – fáze dokumentu podle dne (DECISIONS) |
| 2 | **Data/parser:** kotva parseru je `D+0 = 2020-01-06`, tech. zadání uvádí `2000-01-01`. | obejito – harness i UI pracují s relativními časy `D±N` |
| 3 | **Data:** 537 `OPE.Protokol` na 500 případů – u reoperací je druhý protokol (např. SYN-0010, D+6). Název operace se bere z prvního. | zobrazuje se správně jako dokument dne reoperace |
| 4 | **IRIS:** FHIR R4 nemá vyhledávací parametr `encounter` u `AllergyIntolerance`; IRIS vrací `OperationOutcome` místo výsledků. | opraveno – hledání podle pacienta + filtr, `IrisFhirRepository.search` ignoruje `OperationOutcome` |
| 5 | **Můj kód:** FHIR výstup obsahoval prázdná pole (`hasMember: []`, `coding: []`, `dosage: []`), IRIS je odmítala (`EmptyObjectOrArray`). | opraveno (`fhir_out.prune`) + test |
| 6 | **Můj kód:** souběžné analýzy v in-memory úložišti → `dictionary changed size during iteration` (občasně padající testy). | opraveno – zámky |
| 7 | **Můj kód:** když selžou všechny běhy LLM, uložil by se prázdný výsledek → UI by ukázalo „Bez komplikací“. | opraveno – `AnalysisError`, job `failed`, test |
| 8 | **IRIS testy:** kontraktní testy a `iris_check.py` zapisují do IRIS testovací zdroje (`Patient/contract-1`, `Patient/iris-check`, záznamy v `cdc.FewShotCase`), které se pak objeví v aplikaci nad IRIS. Mazat se nesmí (pravidlo 3). | otevřené – pro testy použít samostatný namespace |
| 9 | **Prostředí:** v kontejneru byl nainstalován `httpx2` místo `httpx`; IRIS klient potřebuje `httpx` (je v `backend/requirements.txt`). | vyřešeno instalací |
| 10 | **Zadání:** odkaz `documentation/agents` v zadání = soubor `documentation/AGENTS.md`. | — |
| 12 | **Prostředí agenta:** build Docker image aplikace selhal na TLS proxy (pip uvnitř kontejneru). | neověřeno – ověřit `make up` u týmu |
| 11 | **Few-shot nad IRIS:** pokud index obsahuje záznamy a není nainstalováno `sentence-transformers`, retriever se vypne s chybou v logu a analýza běží bez few-shot. | chování záměrné; pro few-shot `pip install sentence-transformers` |
| 13 | **Můj kód (první běh se skutečným LLM, 2026-11-28):** `OpenAICompatClient._log` používal `context.__dict__`, ale `CallContext` má `slots=True` → každé skutečné volání LLM spadlo na `AttributeError`. Testy to nezachytily (používají `FakeLLMClient`). | opraveno (`asdict`) + regresní test |
| 14 | **Citace (gpt-oss-120b-local, SYN-0001):** model uvedl `D13:L8`, text je na `D13:L10` → mimo ±1 řádek → `CITATION_NOT_FOUND`, léčba se nezapočítala do stupně. | opraveno – záložní hledání v celém citovaném dokumentu (jen exact/normalized, nejbližší řádek první) + testy |
| 15 | **Data (statistiky vedení):** `<Operation DTPropusteni>` obsahuje jen první úsek pobytu. Po překladu v rámci nemocnice (SYN-0008: hlavička D+4, závěrečná zpráva „hospitalizován od: D-2 do: D+20“; SYN-0137 obdobně) je propuštění v hlavičce dřív než úmrtí. | statistiky obejity (pobyt ze závěrečné zprávy); **otevřené** pro zbytek aplikace (časová osa / den propuštění) – ověřit |
| 16 | **Parser:** `Patient` nemá `gender`, `birthDate` ani `deceasedDateTime`. | statistiky obejity (hlavička „[žena, 58 let]“, text závěrečné zprávy); otevřené – doplnit v parseru |
| 17 | **Data:** dataset nemá TNM, laparoskopické výkony, vedlejší MKN-10 kódy komplikací ani kódy výkonů → sloupce TNM 1–4, laparoskopie a „Ostatní komplikace“ vycházejí 0 % (TNM „Neznámé“/„Nevyplněno“). | záměrně nezměněno – nic se nedopočítává; popsáno v poznámkách tabulky |
| 18 | **Prostředí agenta (2026-11-28, statistiky):** chybí `fastapi`, `bcrypt`, `rapidfuzz`, `httpx` a `frontend/node_modules`, instalace balíčků je zablokovaná. Neproběhly: API testy, frontend testy/typecheck/build, `make openapi`. `frontend/src/core/api/schema.d.ts` je doplněný ručně podle Pydantic schémat. Ověřeno jen: nové unit testy (19), výpočet nad 500 XML a nad demo seedem (s náhradou bcrypt), typecheck `src/core`. | **otevřené – spustit `make openapi && make test` (a `npm run build`)** |
| 19 | **Můj kód:** statistiky se cachují 120 s → potvrzení/zamítnutí komplikace by se v rozložení Clavien–Dindo projevilo až po vypršení cache. | opraveno – review akce cache zneplatní; nová analýza se projeví do 120 s |

---

## M1 – Kostra repozitáře — HOTOVO (2026-11-27)
- Hotovo: struktura `backend/` (cdc_harness, app, storage, prompts, rules, tests), `frontend/`, `scripts/`; `Makefile` (zachované cíle parseru + test, test-iris, test-e2e, up, seed, eval…), rozhraní `FhirRepository`, `AppRepository`, `VectorIndex` + in-memory implementace (volitelná JSON perzistence `data/store/`), `.env.example`, CI `.github/workflows/test.yml`.
- Jak ověřit: `make install && make test`

## M2 – Fixture SYN-0001 + čtecí API — HOTOVO (2026-11-27)
- Hotovo: `backend/tests/fixtures/SYN-0001.bundle.json` (výstup parseru kolegy), adaptér `case_from_bundle` (texty z `DocumentReference`, `DiagnosticReport`, `AllergyIntolerance` – na 500 případech 1:1 shodné s XML), čtecí API (pacient, hospitalizace, dny, dokumenty, operace, farmakoterapie).
- Syntetické náhrady: žádné (fixture je ze skutečného parseru).
- Jak ověřit: `cd backend && python -m pytest tests/integration tests/api`

## M2b – IRIS — HOTOVO (2026-11-27)
- Hotovo: `docker/iris-fhir` (setup kolegy podle FHIR AI Hackathon Kit) spuštěn v prostředí agenta; `storage/iris/` (`IrisFhirRepository` přes FHIR REST, `IrisVectorIndex` přes SQL `VECTOR(DOUBLE, n)` + `VECTOR_COSINE`, `IrisAppRepository`); `scripts/iris_check.py`; docker compose profil `iris`.
- Výsledek `iris_check.py`: `FHIR REST write/read: OK`, `SQL VECTOR + VECTOR_COSINE: OK`.
- Kontraktní testy proti IRIS (`make test-iris`): 4/4 prošly. Seed + API nad IRIS (`STORAGE_BACKEND=iris`) funguje, výsledky analýz jsou v IRIS jako `Observation`/`Condition`/`Provenance`…
- Nefunguje / obejito: viz chyby 4, 5, 8. `IrisAppRepository` je zjednodušené (JSON dokumenty v `app.Store`, DECISIONS).
- Jak ověřit: `make docker-up && STORAGE_BACKEND=iris make iris-check && make test-iris`

## M3 – Labely, splity, evaluace, baseline — HOTOVO (bez skutečného běhu) (2026-11-27)
- Hotovo: `cdc_harness/labels.py` (izolovaný loader, normalizace zápisů stupňů, kontroly), `dataset/splits.csv` (train 349 / test 151, stratifikovaně, seed 42, V v obou splitech), `cdc labels-stats`, `cdc eval` (všechny výstupy kap. 12.3: metrics.json, predictions.csv, confusion_matrix.csv/.png, report.md se srovnáním baseline vs. běh, kalibrace, přesnost podle jistoty komplikací, validita citací, tokeny), `cdc baseline` (zero-shot), `cdc predict` (bez labelů).
- Ověřeno s `FakeLLMClient` na celém test splitu (151 případů).
- Otázky pro tým: labely k datasetu FN Brno / unseen – stejný formát?
- Jak ověřit: `make labels-stats`; `cd backend && python -m cdc_harness eval --split test --fake-llm tests/fixtures/llm --fake-embedder`

## M4 – LLM pipeline — HOTOVO (bez skutečného modelu) (2026-11-27)
- Hotovo: segmentace s mapou offsetů, zkrácení kontextu, prompt `extract_v1` (česky, pravidla „co není komplikace“ odvozená z kritérií CDC a vzorců v datech), validace Pydantic + retry s chybou, N běhů paralelně, ověření citací (exact/normalized/fuzzy, ±1 řádek), pravidla `cdc_v1.yaml`, párování komplikací mezi běhy, `support`, `certain/suspected`, `low_support`, hlasování, jistota, všechna varování z kap. 9.3, perioperační události, výsledek kap. 10.1 + 6.7, FHIR mapování, P2 souhrn dne (vypnutý).
- Akceptace: výsledek SYN-0001 s ručními fixtures = stupeň I, komplikace D+5 jistá (support 5/6), run 5 bez komplikace, run 6 s vymyšlenou citací (`CITATION_NOT_FOUND`), run 7 nevalidní JSON (`INVALID_LLM_OUTPUT`); test `content[start:end] == quote` pro každou citaci.
- Syntetické náhrady: `backend/tests/fixtures/llm/SYN-0001/*.json` (`_synthetic: true`).
- Otázky pro tým / ke kontrole se skutečným modelem: dodržuje model „co není komplikace“? Chování anestezie u endoskopie (`anesthesia_unknown_overrides`)? Počty orgánů u JIP?
- Jak ověřit: `cd backend && python -m pytest tests/integration/test_pipeline_syn1.py -v`; s klíčem `python -m cdc_harness classify --case SYN-0001`

## M5 – Few-shot přes Vector Search — HOTOVO (2026-11-27)
- Hotovo: `FakeEmbedder` (testy), `SentenceTransformerEmbedder` (e5, chunky + mean pooling, lokálně), `cdc index-train` (jen train, zdůvodnění z popisu v labelu), výběr 1 na třídu (IIIa, IIIb, IVa, IVb) + 2 nejpodobnější, vyloučení aktuálního případu; in-memory i IRIS `VectorIndex`; `cdc ablation` (full / bez few-shot / N = 1 → report.md).
- Jak ověřit: `cd backend && python -m cdc_harness index-train --fake-embedder && python -m cdc_harness ablation --fake-llm tests/fixtures/llm --fake-embedder --limit 10`

## M6 – Backend — HOTOVO (2026-11-27)
- Hotovo: všechny endpointy kap. 8.2, JWT, role kontrolované na backendu, Moji pacienti, review (confirm/reject/regrade/undo do 10 min) jako nové záznamy + nová verze FHIR `Observation` + `Provenance`, joby v procesu (ThreadPoolExecutor), import XML (originál beze změny v `data/imports/`), `/complications` < 500 ms (čte uložený výsledek).
- Jak ověřit: `cd backend && python -m pytest tests/api -v`

## M7 + M8 – Frontend — HOTOVO (2026-11-27)
- Hotovo: React + TS + Vite + Tailwind, layout podle návrhu (horní lišta, levá lišta s hledáním a Moji pacienti, hlavička, důvod hospitalizace, tabulka komplikací červená/žlutá/zelená s přesnými citacemi, Potvrdit/Zamítnout/Změnit stupeň/Historie, toast „Vrátit“, zamítnuté návrhy, svislá časová osa se sbalováním, sousedními dny, bloky před přijetím/po propuštění, rozkliknutí dne s plnými texty a zvýrazněním citací, den operace s protokolem a perioperačními komplikacemi, předchozí hospitalizace, souhlasy), stavy načítání/chyba/prázdno/analýza probíhá, mobilní zobrazení (hamburger, karty), optimistické aktualizace s rollbackem, typy z OpenAPI.
- Mobilní aplikace: sdílitelné jádro `src/core` (bez DOM/React, hlídá test), hooky použitelné v React Native, Bearer token, `TokenStore` rozhraní.
- Jak ověřit: `make test-frontend`, `make test-e2e`

## M9 – Farmakoterapie — HOTOVO (2026-11-27)
- Hotovo: deterministicky eRecept (`MedicationRequest` → propouštěcí), LLM z textu (prompt `medication_v1`, ověřené citace, neověřené se zahodí), kategorie podle ATC mají přednost před odhadem LLM, alergie a nežádoucí účinky; stránka s panely alergií/NÚ, fázemi, skupinami, „nezaznamenáno“, filtrem sledovaných kategorií, citacemi.
- Akceptace: SYN-0001 – cefazolin perioperačně (ATB), Controloc předoperačně, alergie PNC – exantém.
- Jak ověřit: `cd backend && python -m pytest tests/integration/test_pipeline_syn1.py::test_medication tests/api/test_api.py::test_operation_and_medication`

## M10 – Seed, README, responzivita — HOTOVO (2026-11-27)
- Hotovo: `scripts/seed_demo.py` (5 uživatelů, 7 smyšlených pacientů s RČ `99…`, červený/žlutý/zelený/bez analýzy/předchozí hospitalizace/alergie, souhlasy, výsledky ze syntetických fixtures), `scripts/make_demo_fixtures.py`, docker compose (backend + frontend za nginx, volitelně IRIS), README.
- Nefunguje / neověřeno: `docker compose build` image backendu/frontendu v prostředí agenta selhal na TLS proxy sandboxu (`pip` uvnitř buildu nevěří certifikátu proxy) – chyba prostředí, ne projektu; Dockerfiles je potřeba ověřit na běžném stroji. Ověřena IRIS image a běh aplikace bez Dockeru (nad in-memory i nad IRIS).
- Jak ověřit: `make seed && make dev-backend` + `make dev-frontend`, nebo `make up` → http://localhost:8080 (lekar / demo)

## M11 – Android aplikace (režim vizity) — HOTOVO (2026-11-28)
- Hotovo: `packaging/android` – tenký Java WebView shell + samostatný mobilní frontend (HTML/CSS/JS, barvy z `frontend/src/theme/tokens.ts`), přihlášení login/heslo, seznam pacientů seskupený podle posledního `Pobyt:` z nejnovější Epikrízy, hledání jako na webu, detail pacienta s výchozím posledním dnem, otevřeným `Plán:` z nejnovější Epikrízy (D+max) a zavřenými ostatními sekcemi. Adresa serveru jde nastavit v aplikaci i zapéct při buildu.
- Backend: `room`, `latest_plan`, `latest_epikriza_day` v `PatientSummary`/`PatientDetail`, `death_date` v detailu; parsery `latest_epikriza`/`parse_room`/`parse_plan` + testy.
- Testování: `make android-apk`, `make android-waydroid` (VANILLA obraz, instalace a rovnou spuštění), `.github/workflows/android-apk.yml` (artifact + release při tagu).
- Jak ověřit: `cd packaging/android && ./gradlew assembleDebug`; UI lze otevřít i v prohlížeči nad `assets/www` s `?defaultApiBase=http://localhost:8000`.

## M11b – Mobil: režim vizity (zadání mobile_isseues) — HOTOVO (2026-11-28)
- Hotovo: seznam pacientů seskupený podle oddělení (JIP/ARO/ORIM/standard) a pokojů s hvězdičkou „Moji pacienti“, vyhledávání (jméno, ID, RČ); detail pacienta (info, důvod hospitalizace, varování komplikací, svislá rozklikávací časová osa se zvýrazněnými dny operace/komplikací); obrazovka Režim vizity s polem „Dnešek“ (plán z předchozí epikrízy + psaní dnešní epikrízy s auto-save) a časovou osou s výsledky vyšetření.
- Backend: `ward`, `room_number` v `PatientSummary`/`PatientDetail`; `GET/PUT /encounters/{id}/visit-note` (verzovaně v AppRepository); testy (22 unit/API nových, celkem 72 passed).
- Testy: `make test-android` (jsdom smoke test mobilního frontendu). Vizuálně ověřeno ve Waydroidu.
- Problémy/otázky: `mobile_issues.md`.

## M11c – Mobil: komplikace, citace, Farmakoterapie, Moji pacienti — HOTOVO (2026-11-28)
- Hotovo: proklik citace do textu (den v časové ose + zvýraznění, citace v dokumentech), úprava komplikací jako na webu (potvrdit včetně volby stupně, odvolat potvrzení do 10 minut – poté se znovu zobrazí všechna tlačítka, zamítnout s důvodem, změnit stupeň, vrátit akci, historie, odebrat/obnovit citaci), Farmakoterapie i v režimu vizity, přepínač „Všichni / Moji pacienti“, interaktivní hvězdička, souhlasy, přehled předchozích hospitalizací a sbalování dlouhé časové osy (dny bez komplikací). Časová osa je jedna, bez bloků před přijetím / po propuštění.
- Bez backendových změn – použity existující endpointy `/me/favorites`, `/complications/{id}/…`, `/patients/{id}/consents`.
- Testy: `make test-android` rozšířené o všechny výše uvedené akce (jsdom + falešný backend).

## Statistiky pro vedení – VUK_CHI_003_21 — IMPLEMENTOVÁNO, ČÁSTEČNĚ OVĚŘENO (2026-11-28)
- Hotovo: návrh `documentation/statistiky_vedeni.md`; role `management` + účet `vedeni`; konfigurace ukazatele `backend/rules/vuk_chi_003_21.yaml`; `backend/app/services/stats/` (fakta o případu, logistická regrese, O/E·α, 95% IS dle KZP, tabulka 27 sloupců jako na portálu, rozložení Clavien–Dindo); `GET /api/v1/stats/pancreas-resections`; frontend stránka `/statistiky` (tabulka, semafor, legenda, poznámky, filtr roků, seskupení, export CSV); Android odmítne účet vedení.
- Nad 500 případy datasetu: 500 resekcí (452 HPD, 48 LP), 2 úmrtí do 90 dní (SYN-0008, SYN-0137, obě v nemocnici), průměrný věk 67,57, průměrná délka hospitalizace 16,43 dne, chirurgické komplikace 7,40 % (37 reoperací).
- Neověřeno v prostředí agenta: viz chyba 18.
- Jak ověřit: `make openapi && make test`; `make seed && make dev-backend && make dev-frontend` → přihlásit `vedeni` / `demo`.

## Demo dataset se smyšlenými identitami — HOTOVO (2026-11-28)
- Hotovo: `dataset_demo/` (500 XML + `identities.csv`, `staff.csv`), generátor `scripts/make_demo_dataset.py` (+ `scripts/demo_identity.py`), obohacení FHIR `scripts/enrich_demo_fhir.py`, cíle `make demo-dataset`, `build-demo`, `load-demo`; dokumentace `documentation/demo_dataset.md`; testy `backend/tests/unit/test_demo_dataset.py`.
- Ověřeno v prostředí agenta: všech 500 XML validních, mění se jen řádky se zástupnými hodnotami, žádná zástupná hodnota nezůstala; `xml_parser validate` nad `out-demo/fhir` 0 chyb; statistiky nad obohacenými bundly: 3 oddělení (239 / 144 / 117), roky 2022–2025, věk a pohlaví z FHIR `Patient` u všech 500.
- Neověřeno: nahrání do IRIS (`make load-demo`) – v prostředí agenta IRIS neběží.
- Otevřené: statistiky podle lékařů (data připravená v `Procedure.performer`).

## Skutečná data místo D±N + statistiky podle lékařů — HOTOVO (2026-11-28)
- Hotovo: `op_date` v API (encounters, timeline, medication); web (`core/domain/days.ts`, `hooks/dates.tsx`, komponenty) a mobil (`app.js`) ukazují data, `D±N` v tooltipu; demo data mají v textech data místo `D±N`; statistiky čtou dny z textu v obou podobách; rozklik oddělení na operatéry + seskupení „Podle lékaře“, CSV export s rozkliknutými řádky.
- Ověřeno: frontend na zařízení vývojáře – vitest 38/38 (nové `tests/dates.test.tsx`, rozklik ve `tests/stats.test.tsx`), `tsc -b` bez chyb, `vite build`, Android smoke test (`packaging/android/tests/smoke.js`, kontroluje datum na časové ose a u dokumentu); backend unit testy statistik a demo datasetu (31); služby nad demo seedem (`op_date`, timeline, medikace, tabulka s `children`, schémata).
- Neověřeno: backend API testy (`backend/tests/api`) a `make openapi` – v prostředí agenta chybí `fastapi`; `frontend/src/core/api/schema.d.ts` doplněn ručně (`op_date`, `StatsRow.children`, `subgroup`, `group_by: operator`). **Spustit `make openapi && make test`.**

## Dnešní záznam: vložit včerejší záznam, uložit do dokumentace (FHIR) — HOTOVO (2026-11-28)
- Hotovo: `GET/POST /encounters/{id}/daily-record` (`DailyRecordService`), FHIR `DocumentReference` INP.Epikriza (verze na den), web karta „Dnešní záznam“ na detailu pacienta, mobil – tlačítka „Vložit včerejší záznam“ a „Uložit do dokumentace“ v poznámce vizity, den záznamu ze serveru; dokumentace `documentation/denni_zaznam.md`.
- Ověřeno: frontend na zařízení vývojáře – vitest 42/42 (nové `tests/daily.test.tsx`), `tsc -b`, Android smoke test (vložení včerejšího záznamu, koncept ke dni záznamu, uložení do dokumentace); backend – služba a route funkce nad demo seedem (simulovaný dnešek D+11, včerejší záznam D+10, uložení → nový dokument v časové ose a dokumentech dne, druhé uložení = verze 2, další den nabídne záznam z aplikace, validace data a prázdného textu).
- Neověřeno v prostředí agenta: `backend/tests/api/test_api.py::test_daily_record_*` přes HTTP (chybí `fastapi`), `make openapi` (TS typy doplněny ručně), uložení do IRIS.


## Analýzy demo pacientů: lokální výpočet, export, import na server — IMPLEMENTOVÁNO (2026-11-28)
- Hotovo: výběr `dataset_demo/vyber_analyzy.csv` (`scripts/select_demo_sample.py`, `make select-demo`); `scripts/seed_test_analyses.py --cases/--limit`; `scripts/export_analyses.py`, `scripts/import_analyses.py`; cíle `make analyze-demo`, `export-analyses`, `import-analyses`; `make deploy-vps` bez `.env`; `LLM_SERVER_TYPE=anthropic`, `LLM_MAX_TOKENS`; dokumentace `documentation/analyzy_demo.md`.
- Ověřeno v prostředí agenta: unit + integration testy backendu 92/92 (nové `test_export_import_analyses.py`, test klienta pro Claude), výběr 100 případů (rozložení v dokumentaci), `make -n` nových cílů.
- Neověřeno: běh proti IRIS a skutečnému modelu (spouští vývojář: `make analyze-demo LIMIT=5`), skutečné volání Claude API (bez klíče).
