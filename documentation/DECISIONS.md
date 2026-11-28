# DECISIONS

Formát: datum – rozhodnutí – důvod.

## Data a rozhraní s parserem

- **2026-11-27 – Rozhraní parseru = Python funkce.** `cdc_harness.case.parse_xml(path) -> FHIR Bundle` volá kolegův parser `src/xml_parser` (`ingest.parse_patient_file` + `mapping.Mapper` + `build.make_bundle`) se `SpecManager(update=False)`, takže běh aplikace nikdy nemění spec soubory parseru. – Parser už je v repozitáři, HTTP vrstva by nic nepřinesla.
- **2026-11-27 – Fixture `backend/tests/fixtures/SYN-0001.bundle.json` je vygenerovaná parserem, ne psaná ručně.** Test `test_fixture_matches_parser` hlídá, že odpovídá aktuálnímu výstupu parseru. – Parser existuje; ručně psaný bundle by se od skutečného výstupu rozcházel.
- **2026-11-27 – Harness pracuje s relativními časy z extension `source-relative-datetime`, ne s absolutními daty.** Parser používá kotvu `D+0 = 2020-01-06` (ne `2000-01-01` z tech. zadání); pro harness i UI je podstatný jen den `D±N`. – Nezávislost na volbě kotvy.
- **2026-11-27 – Texty dokumentů se berou z `DocumentReference.content.attachment.data`, `DiagnosticReport.presentedForm` (RIS.Nalez, LAB.Metoda) a `AllergyIntolerance.code.text` (PAC.Alergie).** Test ověřuje pro všech 500 případů, že texty jsou 1:1 shodné s `<Content>` v XML. – Parser ukládá různé typy dokumentů do různých FHIR zdrojů.
- **2026-11-27 – Fáze dokumentu (předoperační/operace/pooperační) se určuje podle dne, ne podle hodiny.** V datech mají dokumenty dne operace často čas před `op_start` (epikríza D+0 05:56 popisuje stav po operaci, která začala v 08:00). – Podle hodiny by se pooperační epikríza D+0 označila jako předoperační.
- **2026-11-27 – ID případu (`SYN-xxxx`) se bere z `Encounter.identifier` (pseudonym), jinak z `Patient.identifier`.** Demo seed tak může navázat víc případů (hospitalizací) na jednoho smyšleného pacienta.
- **2026-11-27 – Splity: `dataset/splits.csv`, stratifikovaně podle stupně, train 70 % / test 30 %, seed 42** (`cdc make-splits`). Každá třída s ≥ 2 případy je v obou splitech (V: 1 train, 1 test). Výsledek: train 349, test 151. `labels.csv` se nemění.
- **2026-11-28 – Demo běží nad train splitem, test zůstává pro evaluaci.** `make renew_demo` načte 349 train případů a vygeneruje syntetické fixtures z train labelů (`llm_train/`). `make renew_test` je jen explicitní test showcase (`llm_test/`, data odvozená z test labelů) a nesmí se použít pro evaluaci. – Demo `seed_demo.py` stojí jen na train případech (SYN-0001, 0002, 0004, 0005, 0006, 0010, 0012, 0272; do 2026-11-28 obsahovalo i testové SYN-0003 a SYN-0009, nahrazeny train případy stejného typu); test je held-out a nesmí protékat do dema ani do fixtures pro měření.

- **2026-11-28 – Pravidla `cdc_v2` (z analýzy chyb dev běhu v1, `documentation/evaluace/2026-11-28_dev_v1.md`).** (1) Pobyt na JIP/ARO se do stupně IV počítá jen s doloženým selháním orgánu (počet ≥ 1); jinak varování `ICU_WITHOUT_ORGAN_DYSFUNCTION` a stupeň z ostatní léčby. – Všech 18 labelů IV/V v trainu má ORIM + UPV/CVVHDF/šok; 7 případů IIIa/IIIb s „Pobyt: JIP“ po výkonu dostávalo IVa/IVb. (2) Anestezie zákroku „unknown“ se doplní z řádku ověřené citace („v LA“, „V CA“, „v celkové anestezii“…); zkratky LA/CA jen velkými písmeny („v ca 4 cm“ = cca). – Ve všech 5 případech „unknown“ byla anestezie doslova v citované větě; nic se neodhaduje, v souladu s kritérii týmu („neodhadovat IIIa/IIIb“). `cdc_v1` zůstává pro srovnání.
- **2026-11-28 – Prázdné dokumenty typů INP.HospZprava, RCP.Hlavicka, AMB.Karta → `INCOMPLETE_DOCUMENTATION` jen jako info** (`config.yaml` → `documents.always_empty_types`). – Jsou prázdné ve všech 500 případech (záznamy jen s metadaty); varování snižovalo jistotu u každého případu o 10 % a při shodě 3/5 běhů vedlo k `not_assigned`. Prázdný jiný dokument dál snižuje jistotu.
- **2026-11-28 – Léčba se v komplikaci slučuje podle (typ, anestezie, ověřeno)** se všemi citacemi. – Model cituje stejnou drenáž z každé denní epikrízy (až 20× totéž v UI).

- **2026-11-28 – Lékař může odebrat citaci AI jako nerelevantní** (`POST /complications/{id}/citations/{cit}/remove`, `…/restore`). Uloží se jako review akce s pozicí v originálním textu (dokument, start, konec) + FHIR `Provenance` (`irrelevant_citation`); stav ani stupeň komplikace se nemění. – Odebrání se váže na úsek textu, ne na analýzu, takže platí i po nové analýze téže hospitalizace. Model se ze zpětné vazby automaticky nepřeučuje (bezpečnost, srovnatelnost evaluace); učení probíhá přes `make feedback-export` a vědomé úpravy promptu/pravidel (`documentation/zpetna_vazba.md`).
- **2026-11-28 – Nad dokumenty dne se už neopakuje rámeček s komplikací a citacemi** (zpětná vazba týmu); komplikace je jen v tabulce nahoře. Citace v tabulce komplikací jsou bez uvozovek (zpětná vazba týmu).

## LLM modul

- **2026-11-27 – Výchozí konfigurace LLM: brána UK `https://litellm.hpc.cuni.cz/v1`, model `gpt-oss-120b-local`, `server_type: litellm` (JSON schema přes `response_format`).** Přepnutí na vLLM/Ollama/llama.cpp = `server_type`, `LLM_BASE_URL`, `LLM_MODEL`. – Podle kap. 6.6; výběr modelu má proběhnout evaluací.
- **2026-11-27 – Prompty jsou česky** (`backend/prompts/*_v1.md`), kód a komentáře anglicky. Prompt obsahuje explicitní seznam „co není komplikace“ (plánovaná péče, doplňková PN do plného zatížení EV, korekce glykémie inzulinem dle schématu, přechodná subfebrilie bez terapie, nauzea bez terapie, amyláza v drénu < 3× sérová, peroperační události…). – Tyto vzorce se v datech opakují u případů bez komplikací; jsou to i obecná klinická pravidla Clavien–Dindo (`documentation/klasifikace CDC kriteria`).
- **2026-11-27 – Příklad v promptu je jen schéma se zástupnými hodnotami `<…>`, ne skutečný text.** – Skutečný text z datasetu by model mohl kopírovat do jiných případů.
- **2026-11-27 – `organ_dysfunction.count` je v extrakci nullable (`null` = neznámý).** Pravidla: JIP + 0 orgánů → IVa, neznámý počet → {IVa, IVb} + `ORGAN_COUNT_UNKNOWN`. Počet orgánů bez ověřené citace se bere jako neznámý. – Odlišení „žádný orgán“ od „neuvedeno“.
- **2026-11-27 – Prompt: relaparotomie/reoperace na sále bez zmínky o anestezii → `general`.** U endoskopie/drenáže/embolizace bez zmínky → `unknown`. – Reoperace probíhá standardně v celkové anestezii; u ostatních zákroků model nemá hádat (kritéria CDC).
- **2026-11-27 – `rules/cdc_v1.yaml`: `anesthesia_unknown_overrides: intervention_endoscopic → IIIa`** (varování `ANESTHESIA_UNKNOWN` zůstává, závažnost `info`). – Labely train splitu hodnotí akutní endoskopickou hemostázu (GFS) bez uvedené anestezie jako IIIa. Ladit dál na train.
- **2026-11-27 – `bedside_procedure` (znovuzavedení NGS) = I.** – Labely (`I - pooperační nauzea a zvracení, antiemetika, opakované zavedení NGS`).
- **2026-11-27 – Komplikace s ověřenou citací, ale bez ověřené léčby = I (`no_treatment`).** Komplikace bez jediné ověřené citace se vyřadí (varování `CITATION_NOT_FOUND`). – Tech. zadání kap. 7.5 a 8.
- **2026-11-27 – Shoda hlasů při agregaci se rozhoduje ve prospěch závažnějšího stupně.** – Nepřehlédnout komplikaci; lékař návrh stejně kontroluje.
- **2026-11-27 – `RUN_DISAGREEMENT` se do penalizace jistoty nezapočítává** (už je obsažen v `agreement`). – Jinak by se neshoda běhů penalizovala dvakrát.
- **2026-11-27 – Stupeň komplikace při párování běhů: shodují-li se všechny běhy na množině kandidátů, použije se; jinak sjednocení kandidátů (→ `suspected`).** Reprezentant komplikace = verze z „nejlepšího“ běhu (shoda s výsledným stupněm, nejvíc ověřených citací).
- **2026-11-27 – Analýza, ve které není validní ani jeden běh LLM, končí chybou (`AnalysisError`), výsledek se neukládá.** – Prázdný výsledek by UI zobrazilo jako „Bez komplikací“, což zadání výslovně zakazuje.
- **2026-11-27 – Few-shot zdůvodnění (`Rationale`) se generuje deterministicky z popisu v labelu (`dindo_clavien_raw`), ne LLM.** – Popis od experta je přesnější než generované zdůvodnění a nic nestojí; LLM varianta jde doplnit.
- **2026-11-27 – Odhad počtu tokenů = počet znaků / 3** (bez stahování tokenizeru). Nejdelší případ datasetu má ~28 tis. znaků (~9 tis. tokenů), limit promptu 32 tis. tokenů. – Testy nesmí nic stahovat.
- **2026-11-27 – Evaluace běží bez extrakce farmakoterapie** (`with_medication=False`). – Farmakoterapie nemá labely a zbytečně by zdvojnásobila cenu.
- **2026-11-27 – P2 souhrn dne je implementovaný (`day_summary.enabled`), ve výchozí konfiguraci vypnutý.** UI bez něj zobrazuje P1 (typy dokumentů dne). – Šetří volání LLM; zapnout po ověření kvality.

## Backend a úložiště

- **2026-11-27 – IRIS `AppRepository` ukládá tabulky aplikace jako JSON dokumenty v `app.Store`** (stejná logika jako in-memory). – Zjednodušení; relační schéma z kap. 8.3 jde doplnit za stejným rozhraním.
- **2026-11-27 – Výsledky analýz se ukládají verzovaně do `AppRepository` (rychlé čtení, < 500 ms) a zrcadlí do FHIR** (`Observation`, `Condition`, `Device`, `Provenance`, `MedicationStatement`, `AllergyIntolerance`, `AdverseEvent`, nová verze operačního `Procedure` s `complication`). Review akce = nový záznam + nová verze `Observation` + `Provenance`. Nic se nemaže.
- **2026-11-27 – ID komplikace v API = `<analysis_id>.<C1>`.** Review akce se vážou na konkrétní verzi analýzy; nová analýza má nové komplikace.
- **2026-11-27 – „Vrátit“ (undo) je nový záznam `undo`, který ruší poslední platnou akci (do 10 minut).**
- **2026-11-27 – Pacient vidí jen komplikace se stavem `confirmed`/`regraded`.** Má-li hospitalizace jen nepotvrzené návrhy AI, pacient vidí „Čeká na kontrolu lékařem“, nikdy „Bez komplikací“.
- **2026-11-27 – Demo bez LLM: `LLM_MODE=fake|auto` přehrává syntetické fixtures** (`backend/tests/fixtures/llm` + `llm_demo`). Případ bez fixtures selže s jasnou chybou. – Demo musí fungovat bez klíče (kap. 10).
- **2026-11-27 – Předchozí hospitalizace v demu: posunutý `Encounter.period` (−420 dní) jen pro zobrazení.** Relativní časy dokumentů zůstávají. – Všechny případy datasetu mají stejnou kotvu.
- **2026-11-27 – Import ukládá originál do `data/imports/<import_id>/<původní název>`.** – Parser bere pseudonym z názvu souboru.

## Frontend a mobilní verze

- **2026-11-27 – Jedna responzivní webová aplikace (React + TS + Vite + Tailwind 3), PWA manifest.** Zamýšlená mobilní aplikace může sdílet `frontend/src/core` (čisté TS: API klient, typy z OpenAPI, doménová logika) a hooky (React Query funguje i v React Native). Test `core-purity` hlídá, že `core` nepoužívá DOM/React/web API. Token se ukládá přes rozhraní `TokenStore` (web: localStorage, mobil: secure storage), API používá Bearer token (žádné cookies) – funguje i z nativní aplikace.
- **2026-11-27 – Pevné verze knihoven** (React 18.3, Vite 5.4, Tailwind 3.4, TypeScript 5.6, Vitest 2.1, Playwright 1.63). – Ověřené, stabilní kombinace; Playwright odpovídá předinstalovanému prohlížeči.
- **2026-11-27 – Výstupní schémata API mají povinná všechna pole** (`json_schema_serialization_defaults_required`). – Přesné TS typy pro web i mobil.
- **2026-11-27 – Logika časové osy (sbalování dnů, sousední dny) je ve frontend `core`, backend vrací všechny dny s příznaky.** – Snadnější změny UI, sdílené s mobilem.
