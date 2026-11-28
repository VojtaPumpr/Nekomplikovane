# Statistiky pro vedení nemocnice – Porovnání výstupů dle oddělení

Návrh a popis implementace funkce, která vedení nemocnice ukazuje ukazatel kvality
**VUK_CHI_003_21 – 90denní mortalita pacientů po resekčním výkonu na pankreatu**
(Portál ukazatelů kvality KZP, <https://puk.kancelarzp.cz/90denni-mortalita-pacientu-po-resekcnim-vykonu-na-pankreatu/>)
ve stejné podobě jako tabulka „Porovnání výstupů dle statusu centra“ na portálu. Místo
řádků „centra / necentra“ má naše tabulka **řádky podle oddělení** nemocnice.

Stav: implementováno (backend, webová/desktop aplikace). Mobilní aplikace funkci záměrně nemá.
Rozhodnutí jsou v `DECISIONS.md` (sekce Statistiky pro vedení), nalezené problémy v `PROGRESS.md` (č. 15–19).

## 1. Cíl a kdo to uvidí

| | |
|---|---|
| Uživatel | **vedení nemocnice** – nová role `management` („Vedení“), demo účet `vedeni` / `demo` |
| Kdo dál | `admin` (správa systému). Lékaři, personál a pacienti **nemají přístup** (API vrací 403, položka v menu se jim nezobrazí). |
| Co vedení **nevidí** | Detail pacientů. Role `management` nemá přístup k vyhledávání ani k detailu pacienta – vidí jen agregovaná čísla. To odpovídá doporučení odborného panelu KZP (ukazatel je vhodný „pro interní využití poskytovatelem ke zlepšení kvality péče“). |
| Kde | Webová aplikace a desktop (Electron) – stránka **Statistiky** (`/statistiky`). Mobilní aplikace (Android, režim vizity) ji nemá; přihlášení účtem vedení tam zobrazí vysvětlení. |

## 2. Jak to zapadá do architektury

```
FHIR (IRIS / memory)            výsledky analýz + review lékařů
        │                                   │
        ▼                                   ▼
ClinicalService.case()  ──►  stats/facts.py: CaseFacts (1 řádek = 1 hospitalizace s resekcí)
                                            │  věk, pohlaví, délka hospitalizace, výkon, diagnózy,
                                            │  léky (ATC), úmrtí do 90 dní / v nemocnici,
                                            │  komplikace (MKN-10 dle KZP + Clavien–Dindo), TNM …
                                            ▼
                             stats/indicators.py (čistá matematika, bez I/O)
                                            │  logistická regrese, O/E·α, 95% IS, podíly
                                            ▼
                    GET /api/v1/stats/pancreas-resections  (role management, admin)
                                            ▼
                         frontend: StatsPage + IndicatorTable (/statistiky)
```

- **Výpočet je deterministický**, bez LLM. Jediné, co pochází z AI, jsou komplikace
  Clavien–Dindo – a ty se berou ve stavu po revizi lékařem (potvrzené / přeřazené mají přednost,
  zamítnuté se nepočítají).
- Konfigurace ukazatele (kódy výkonů, MKN-10 skupiny, ATC, referenční hodnoty ČR, přiřazení
  oddělení) je v jednom souboru **`backend/rules/vuk_chi_003_21.yaml`** – při aktualizaci
  portálu (nové období) se mění jen tento soubor.
- Fakta o případech se cachují (stejně jako `ClinicalService`), přepočet tabulky je rychlý.

## 3. Řádky tabulky

1. **Referenční hodnoty (ČR, 2022–2024)** – národní hodnoty z portálu KZP (počet 2334,
   standardizovaná 90denní mortalita 6,64 %, standardizovaná nemocniční mortalita 5,06 %, chirurgické komplikace 36,16 %,
   ostatní komplikace 19,92 %). Ostatní sloupce „–“, stejně jako na portálu.
2. **Jeden řádek za každé oddělení** nemocnice, které ve zvoleném období provedlo aspoň jednu
   resekci pankreatu.
3. **Nemocnice celkem**.

Přepínač **„Seskupit podle“**: oddělení (výchozí) / lékaře / typu výkonu (HPD, LP, TPD, …).

**Rozklik na lékaře:** v pohledu podle oddělení jde každé oddělení rozkliknout (▸) – pod ním se
zobrazí řádky jeho **operatérů** se stejnými 27 sloupci (standardizace stejným modelem jako
celá nemocnice, u malých počtů poznámka „malý počet případů“). Operatér = `Procedure.performer`
s funkcí „operatér“ u primární resekce; případy bez něj jsou v řádku „Operatér neuveden“.
Pohled „Podle lékaře“ ukazuje všechny operatéry v jedné úrovni. CSV export obsahuje i rozkliknuté
řádky. Pozor: u jednotlivých lékařů jsou počty malé a výsledky statisticky nespolehlivé –
KZP výsledkové ukazatele na úrovni jednotlivců nedoporučuje zveřejňovat; jsou jen pro interní
řízení kvality vedením.

Demo data (`dataset_demo/`, `documentation/demo_dataset.md`) mají tři oddělení a operatéry,
anonymní dataset hackathonu jedno oddělení bez operatérů.

**Odkud se bere oddělení:** dataset ho neobsahuje (všechny případy jsou z jedné chirurgické
kliniky). Pořadí zdrojů:
1. `Encounter.serviceProvider.display` (pokud ho budoucí import z NIS vyplní),
2. ruční přiřazení případu v `vuk_chi_003_21.yaml` → `departments.assignments`,
3. výchozí oddělení z konfigurace (`Chirurgická klinika`).

Filtr **období**: rok operace od–do (výchozí celé dostupné období).

## 4. Sloupce – definice a zdroj v našich datech

Názvy a pořadí sloupců jsou **přesně jako na portálu**. Procenta s počtem v závorce
(„6,26 % (120)“) tam, kde to dělá portál.

| Sloupec (portál) | Výpočet u nás | Zdroj v datech |
|---|---|---|
| Počet případů | počet hospitalizací s primární resekcí | Procedure (OPE.Protokol) – název výkonu |
| Standardizovaná 90denní mortalita | R = O/E · α (viz kap. 5) | |
| Interval spolehlivosti | 95% IS dle vzorce KZP | |
| Průměrný věk | věk v den operace | Patient.birthDate; když chybí, hlavička závěrečné zprávy „[žena, 58 let]“ |
| Průměrná délka hospitalizace | propuštění − přijetí (dny), celý pobyt včetně překladů v nemocnici | závěrečná zpráva „hospitalizován od – do“, jinak hlavička operace |
| Hrubá 90denní mortalita | úmrtí do 90 dní od operace / počet | Patient.deceasedDateTime, závěrečná zpráva („Nemocný ZEMŘEL“, „exitus letalis“), Clavien–Dindo **V** |
| Standardizovaná nemocniční mortalita | jako 90denní, ale úmrtí během hospitalizace | totéž + datum propuštění |
| Chirurgické komplikace | MKN-10 T81*, K65*, K66*, K56*, K63.2 **nebo** další operace za hospitalizace (relaparotomie – druhý operační protokol) | Condition (diagnózy hospitalizace), Procedure (další operace) |
| Ostatní komplikace | MKN-10 A40*, A41*, U04.9, J95.2, J96.0, J96.9, R65* | Condition |
| Podíl laparoskopických výkonů | název výkonu obsahuje laparoskop/robot | Procedure |
| TPD / LP / HPD / DTP | typ resekce podle názvu výkonu | Procedure |
| Podíl pacientů s diagnózou C25* / C* | hlavní diagnóza | REDCap dg / DGZakladni |
| Podíl pacientů s chemoterapií | ATC L01*/L02* nebo zmínka o (neo)adjuvantní chemoterapii v anamnéze | MedicationRequest, text dokumentů před operací |
| Podíl pacientů s radioterapií | zmínka o radioterapii v textu před operací (s negací „bez…“) | text dokumentů |
| Podíl pacientů s diabetem | MKN-10 E10–E14, ATC A10* nebo diabetes v OA | Condition, MedicationRequest, text OA |
| Podíl pacientů s antikoagulací | ATC B01* předepsaný před operací nebo antikoagulancium/antiagregans ve FA | MedicationRequest (RCP.Lek), text FA |
| Podíl pacientů s hypertenzí | ATC C02* (definice KZP) nebo hypertenze v osobní anamnéze (OA) | MedicationRequest, text OA |
| TNM Stadium 1–4 | stadium z textu („stadium III“, „st. IIb“) | text dokumentů |
| TNM Stadium Neznámé | onkologická dg (C*), stadium v textu nenalezeno | |
| TNM Stadium Nevyplněno | neonkologická diagnóza | |

Pod tabulkou je stejná legenda jako na portálu (TPD, LP, HPD, DTP) a vysvětlivky metodiky.

**Navíc oproti portálu** (náš přínos, v samostatném bloku pod tabulkou, aby tabulka zůstala
přesně jako na portálu): rozložení nejvyšší komplikace podle Clavien–Dindo na oddělení
a počet případů čekajících na revizi lékařem.

## 5. Standardizovaná mortalita a interval spolehlivosti

Podle metodiky KZP (převzaté z AHRQ):

- **O_h** = pozorovaná mortalita oddělení (zemřelí / n_h)
- **E_h** = průměr predikovaných pravděpodobností úmrtí ŷ_j pacientů oddělení z modelu
  logistické regrese
- **R_h = O_h / E_h · α**
- **var(R_h) = (α/E_h)² · (1/n_h)² · Σ ŷ_j(1−ŷ_j)**, **95% IS = R_h ± 1,96 · √var(R_h)**

Model: adjustační faktory **věk a pohlaví** (jediné, které KZP ověřilo jako signifikantní).

Rozhodnutí (viz `DECISIONS.md`):
- Národní koeficienty modelu KZP nejsou zveřejněné, proto se model **učí na datech nemocnice**
  (všechna oddělení, zvolené období). Logistická regrese s malou L2 penalizací (stabilita při
  málo úmrtích).
- **α = hrubá mortalita celé nemocnice** v období (interní reference). Standardizovaná hodnota
  tedy odpovídá na otázku „jak by na tom oddělení bylo, kdyby léčilo stejné pacienty jako
  nemocnice jako celek“. Řádek *Nemocnice celkem* má proto standardizovanou = hrubou mortalitu.
- **Semafor** (barva hodnoty) se počítá proti **národní referenci 6,64 %** jako na portálu:
  celý IS nad → červená, celý pod → zelená, jinak oranžová.
- Bez úmrtí v období model nelze naučit → očekávané riziko i α = národní reference (bez adjustace), u hodnoty je poznámka. Interval spolehlivosti tak zůstane smysluplný (např. 0 úmrtí ze 7 → „0,00 %; 18,44 %“, oranžová), místo aby spadl na „0 %; 0 %“.

## 6. Omezení dat (zobrazují se i v aplikaci)

- **Sledování do 90 dní:** dokumentace v datasetu končí typicky kolem D+30. Úmrtí po tomto
  okně se nemusí v dokumentech objevit. Tabulka ukazuje počet případů se sledováním kratším
  než 90 dní bez doloženého úmrtí. Do produkce: napojit datum úmrtí z registru pojištěnců
  (`Patient.deceasedDateTime`) – kód ho už čte.
- **Komplikace dle MKN-10:** dataset kóduje vedlejší diagnózy jen částečně; sloupce
  „Chirurgické/Ostatní komplikace“ proto mohou být podhodnocené. Doplňkový blok s Clavien–Dindo
  ukazuje komplikace, které našel LLM modul a potvrdil lékař.
- **TNM** není ve strukturovaných datech – jen z textu; NOR není napojen.
- Výsledky z demo dat jsou syntetické a nejsou výstupem skutečné nemocnice.

## 7. API

`GET /api/v1/stats/pancreas-resections?group_by=department|operator|operation&year_from=&year_to=`
(role `management`, `admin`) → `IndicatorTable`:

```json
{
  "indicator_code": "VUK_CHI_003_21",
  "title": "Porovnání výstupů dle oddělení",
  "group_by": "department",
  "period": {"year_from": 2020, "year_to": 2020, "available_years": [2020]},
  "columns": [{"key": "cases", "label": "Počet případů", "group": "…"}],
  "reference": {"label": "Referenční hodnoty (ČR, 2022–2024)", "cells": {"cases": {"text": "2334"}}},
  "rows": [{"label": "Chirurgická klinika", "kind": "group", "cells": {"std_mortality_90": {"text": "…", "value": 0.0, "signal": "orange"}},
            "children": [{"label": "MUDr. Jan Novák", "kind": "subgroup", "cells": {}, "children": []}]}],
  "total": {"label": "Nemocnice celkem", "kind": "total", "cells": {}},
  "notes": ["…"],
  "legend": [{"abbr": "TPD", "text": "Totální pankreatoduodenektomie"}],
  "cdc_distribution": [{"label": "Chirurgická klinika", "counts": {"0": 10, "I": 3}}]
}
```

Formátování čísel (česká desetinná čárka, „x,xx %“, „(n)“) dělá backend – frontend a případný
export zobrazí stejné řetězce jako portál. Číselná hodnota je u každé buňky zvlášť (`value`)
pro řazení a export.

## 8. Frontend

- Nová stránka `StatsPage` (`/statistiky`), prezentační komponenta `IndicatorTable`
  (vodorovně posuvná tabulka, první sloupec ukotvený, oranžová hlavička jako na portálu,
  barvy přes `theme/`).
- Role `management`: bez postranního panelu s pacienty, po přihlášení rovnou na Statistiky.
  `admin`: položka „Statistiky“ v menu uživatele.
- Filtry: období (rok od–do), seskupení (oddělení / typ výkonu); tlačítko **Export CSV**
  (stejné řetězce jako tabulka, oddělovač `;`).

## 9. Testy

- `backend/tests/unit/test_stats_indicators.py` – vzorce (O/E·α, IS proti ručně spočtenému
  příkladu, logistická regrese, formátování, semafor).
- `backend/tests/unit/test_stats_facts.py` – extrakce faktů (typ výkonu, MKN-10 skupiny, ATC,
  negace radioterapie, TNM, úmrtí do 90 dní).
- `backend/tests/api/test_api.py` – přístup podle rolí (vedení 200, lékař 403, pacient 403)
  a tvar odpovědi nad demo daty.
- `frontend/tests/stats.test.tsx` – vykreslení tabulky, semafor, CSV export.

## 10. Další kroky

- Napojit datum úmrtí z registru pojištěnců a TNM z NOR.
- Ruční doplnění „stav po 90 dnech“ (živ/zemřel) přímo z aplikace pro případy bez sledování.
- Přidat záložky po letech jako na portálu, až budou data z více let.
