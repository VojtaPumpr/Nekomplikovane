# Testování kvality klasifikace – plán a návod

Cíl: změřit, jak dobře pipeline (`cdc_harness`) určuje stupeň Clavien–Dindo, a výsledek
obhájit. Měří se **jen** příkazy `make …` níže (čtou XML + `dataset/labels.csv`); výsledky
v demu aplikace jsou syntetické a o kvalitě nic neříkají.

## Rozdělení dat (pevné, neměnit)

| sada | případů | k čemu | kde |
|---|---|---|---|
| train | 349 | few-shot příklady, ladění pravidel | `dataset/splits.csv` |
| **dev** (část trainu) | 50 | **ladění** promptu / pravidel / citací | `eval/dev_cases.txt` |
| **test** | 151 | **jen finální měření**, jednou, se zmrazenou konfigurací | `dataset/splits.csv` |

Rozložení stupňů:

| stupeň | train | dev | test |
|---|---|---|---|
| bez komplikací | 202 | 20 | 86 |
| I | 52 | 8 | 23 |
| II | 38 | 7 | 17 |
| IIIa | 21 | 5 | 9 |
| IIIb | 18 | 5 | 7 |
| IVa | 10 | 3 | 5 |
| IVb | 7 | 2 | 3 |
| V | 1 | 0 | 1 |

- Dev je **nadvzorkovaná** na vzácné stupně (jinak by v ní IIIb–IVb skoro nebyly). Accuracy
  na dev proto není srovnatelná s testem – při ladění sledujte hlavně macro-F1 a chyby.
- Na testu mají IVb a V jen 3 a 1 případ → F1 těchto tříd se nedá interpretovat,
  hodnoťte je jednotlivě (správně / špatně a proč).
- Pojistky: `make baseline|eval|ablation` (test) bez `FINAL=1` skončí chybou;
  `make renew_test` bez `ALLOW_TEST_SHOWCASE=1` taky (test se nenahrává do aplikace).

## Co se měří (`runs/<běh>/report.md`, `metrics.json`)

| metrika | význam | proč |
|---|---|---|
| `accuracy` | podíl případů se správným stupněm | celkový dojem |
| `macro_f1` | průměr F1 přes stupně | **hlavní číslo** – vzácné stupně mají stejnou váhu |
| `missed_complications` | label má komplikaci, model řekl „bez komplikací“ | **klinicky nejhorší chyba** |
| `false_alarms` | label bez komplikací, model komplikaci našel | zátěž pro lékaře |
| `detection_sensitivity / specificity` | najde vůbec komplikaci? | nezávislé na stupni |
| `mean_abs_grade_error` | průměrně o kolik stupňů vedle (bez komplikací < I < … < V) | I místo II je menší chyba než I místo IVa |
| `off_by_2_plus`, `under_graded`, `over_graded` | velké chyby, podhodnocení / nadhodnocení | podhodnocení je horší |
| `within_one_grade` | podíl max. o 1 stupeň vedle | |
| `coverage` | podíl případů, kde vyšel stupeň (ne `not_assigned`) | selhání modelu |
| kalibrace, přesnost podle jistoty | odpovídá „high“ jistota méně chybám? | důvěra v UI |
| validita citací | podíl citací exact / normalized / fuzzy | citace jsou hlavní slib aplikace |
| tokeny, latence | cena a čas na případ | provoz |

Ke každému běhu vznikne i **`errors.csv`** – chybné případy seřazené podle priority
(`1_missed`, `2_off_by_2_plus`, `3_false_alarm`, `4_off_by_1`) s prázdnými sloupci
`cause`, `note`, `proposed_fix` pro ruční analýzu (krok 5).

## Pevná konfigurace pro srovnávání

Výchozí (`backend/config.yaml`): model `gpt-oss-120b-local`, prompt `extract_v1`,
pravidla `cdc_v1`, plný režim N = 5 běhů (od 2026-11-28 výchozí 3, pro srovnání se staršími běhy `--n-runs 5`), teplota 0,7. Few-shot jen pokud je naplněný index.

- Během ladění měňte **jen jednu věc** mezi dvěma běhy a uveďte ji v `NAME=`.
- Každý běh má vlastní složku `runs/<datum_čas>_dev_<NAME>` a v ní kopii promptů, pravidel,
  `config.yaml` a `versions.json` – vždy je dohledatelné, s čím vznikl.
- Změna promptu = nový soubor (`extract_v2.md`) a přepnutí v `config.yaml`, ne přepis `v1`
  (verze se propisuje do výsledku).
- Složka `runs/` je v `.gitignore`. Výsledky, které chcete sdílet, zkopírujte (report.md,
  metrics.json, errors.csv – ne `results/*.json` a ne `llm_logs`, obsahují texty dokumentace).

## Postup

Všechno v **terminálu s klíčem** (README, kroky 4–5):

```bash
cd ~/mezi_radky_hledej_drozdi && source .venv/bin/activate
export LLM_API_KEY="$(cat ~/api_keys/cuni_litellm)"
```

### Krok 0 – příprava (hotovo)

Dev sada je vygenerovaná v `eval/dev_cases.txt` (`scripts/make_dev_set.py`, seed 42) a je
v repozitáři – **neměnit**, jinak přestanou být běhy srovnatelné.

Volitelně few-shot (lokální embedding model, stahuje se ~2 GB, klíč nepotřebuje):

```bash
pip install sentence-transformers
make index-train
```

Doporučení: první kolo ladění **bez few-shot** (jednodušší, levnější), few-shot pak přidat
jako samostatnou změnu a porovnat (`make ablation-dev`).

### Krok 1 – kontrola dat

```bash
make labels-stats
```

Musí sedět s tabulkou výše (train 349, test 151) a nevypsat problémy s labely.

Ověřeno 2026-11-28: sedí, bez problémů. **Pozor:** triviální „model“, který vždy řekne
„bez komplikací“, má na testu accuracy **0,570** (57 % případů je bez komplikací). Accuracy
kolem 0,6 tedy nic neznamená – proto je hlavní číslo macro-F1 a `missed_complications`.

### Krok 2 – zkouška na 10 dev případech

```bash
make eval-dev-smoke
```

10 dev případů napříč stupni, 1 běh (teplota 0), bez few-shot. Trvá cca 10–20 minut.

Zkontrolujte v `runs/<…>_dev_smoke/`:

- `errors.log` neexistuje nebo je prázdný (žádný případ nespadl), `coverage` = 1,
- `report.md` → **Cena a čas**: tokenů na případ × 5 (plný režim) × 50 = odhad ceny dev běhu,
  × 151 = odhad testu. Orientačně: plný režim ≈ 60–80 tis. tokenů na případ → dev ≈ 3–4 mil.,
  test ≈ 10–12 mil. tokenů; čas dev ≈ 40–60 min, test ≈ 2–3 h (při `WORKERS=2`).
- Rychlejší běh: `make eval-dev WORKERS=4` (víc paralelních případů; pozor na limity brány).

### Krok 3 – ladění na dev sadě (opakovaně)

1. Srovnávací bod a první běh:

   ```bash
   make baseline-dev                 # zero-shot "jaký stupeň?" → runs/baseline_dev
   make eval-dev NAME=v1             # pipeline → runs/<datum>_dev_v1 (report srovná s baseline)
   ```

2. Analýza chyb podle kroku 5 nad `runs/<…>_dev_v1/errors.csv`.
3. **Jedna** oprava podle nejčastější příčiny (prompt → `extract_v2.md`, pravidlo v
   `cdc_v1.yaml` → `cdc_v2.yaml`, ověřování citací v kódu + test).
4. Nový běh se srovnáním s předchozím:

   ```bash
   make eval-dev NAME=v2_ngs_pravidlo PREV=runs/<datum>_dev_v1
   ```

   V `report.md` je tabulka baseline / předchozí běh / aktuální běh. Změnu ponechte, jen když
   zlepší macro-F1 nebo sníží `missed_complications` / `off_by_2_plus` a nic zásadního nezhorší.
   Pozor na náhodu: s teplotou 0,7 se výsledek mezi běhy liší o jednotky procent. Rozdíl
   1–2 případů na 50 není důkaz zlepšení – ověřte opakováním běhu.
5. Opakovat 2–4, dokud se výsledky zlepšují (typicky 3–6 kol).

   **Zkratka pro změny pravidel, ověřování citací a agregace – replay:** odpovědi modelu
   z posledního dev běhu jsou uložené v `runs/llm_logs/calls.jsonl`. Replay je přehraje
   s aktuálním kódem bez volání LLM (zdarma, pár sekund):

   ```bash
   make eval-dev-replay NAME=v2_pravidla                       # vůči poslednímu runs/*_dev_vN
   make eval-dev-replay REPLAY_OF=runs/<běh> NAME=…            # vůči konkrétnímu běhu
   ```

   Kontrola, že replay reprodukuje původní běh: `make eval-dev-replay NAME=check_v1
   EVAL_ARGS="--config eval/configs/v1.yaml"` musí dát stejná čísla jako běh v1.
   Změny **promptu** replay neověří – na ty je potřeba nový `make eval-dev`.
6. Volitelně `make ablation-dev` (full / bez few-shot / N = 1): co přináší few-shot a víc běhů.
   Varianta N = 1 běží s teplotou 0, takže srovnává „N a teplotu“ zároveň.
7. **Zmrazení**: zapište do `documentation/DECISIONS.md` finální konfiguraci (model, prompt,
   pravidla, N, teplota, few-shot ano/ne) a commitněte. Od teď se nic nemění.

### Krok 4 – finální měření na testu (jednou)

```bash
make baseline FINAL=1             # runs/baseline_test
make eval FINAL=1                 # runs/eval_test (srovnání s baseline v report.md)
make eval FINAL=1 RUN=2           # volitelně 2. opakování → runs/eval_test_2 (rozptyl)
make ablation FINAL=1             # volitelně, runs/ablation_test
```

- Výsledky zapsat do `documentation/PROGRESS.md` (tabulka: baseline vs. pipeline, případně
  průměr ± rozdíl dvou běhů) – hlavní čísla: macro-F1, accuracy, missed_complications,
  mean_abs_grade_error, off_by_2_plus, validita citací, tokeny a čas na případ.
- U IVb a V uvést jednotlivé případy (3 + 1) místo procent.
- **Po finálním měření už nic neladit podle testu.** Další ladění znamená nové kolo na dev
  a výsledek na testu se pak musí označit jako „po úpravách“.

### Krok 5 – ruční analýza chyb

Dělá se v každém kole na dev; na testu jen popisně (bez oprav).

1. Otevřít `runs/<běh>/errors.csv` (tabulkový editor, oddělovač `;`). Řádky jsou seřazené:
   `0_not_assigned` (selhání), `1_missed`, `2_off_by_2_plus`, `3_false_alarm`, `4_off_by_1`.
   Projít všechny `0`–`2` a pak doplnit do celkem 15–20 případů.
2. Ke každému případu:
   - `results/<případ>.json` (cesta ve sloupci `result_json`): komplikace, `treatments`
     (`verified`), citace, `warnings`, `runs` (co dal každý běh),
   - label v `dataset/labels.csv` (sloupec `dindo_clavien_raw` – slovní popis),
   - podle potřeby text dokumentace (`dataset/synthetic/<případ>_documents_content.xml`).
3. Do sloupce `cause` napsat **jednu hlavní příčinu**:

   | kód | příčina | typický znak | kde opravit |
   |---|---|---|---|
   | **A** | model – komplikaci nenašel / našel ne-komplikaci / špatný typ léčby | v `complications` chybí nebo přebývá | prompt |
   | **B** | citace – komplikace i léčba nalezeny, ale citace neověřena | `CITATION_NOT_FOUND`, `verified: false` | `citations/verify.py` |
   | **C** | pravidla – komplikace i léčba správně, stupeň z pravidel špatně | ověřená léčba, ale jiný stupeň než label | `rules/cdc_v1.yaml` |
   | **D** | agregace – většina běhů správně, výsledek ne | `runs` se liší, `low_support`, suspektní | prahy `support`, hlasování (`config.yaml`) |
   | **E** | label – podle textu má pravdu model | text dokládá něco jiného než label | nic (zapsat, probrat s lékařem) |
   | **F** | data – chybí text, mimo okno, zkrácený kontext | `INCOMPLETE_DOCUMENTATION`, `CONTEXT_TRUNCATED` | příprava dat / okno |

4. `note`: 1 věta (co přesně se stalo, s ID řádku citace), `proposed_fix`: konkrétní změna.
5. Spočítat chyby podle `cause`. **Nejčastější příčina = další oprava** (krok 3). Případy E
   z výpočtu oprav vynechat, ale v závěrečném reportu uvést (kolik chyb je sporná anotace).
6. Vyplněný `errors.csv` uložit mimo `runs/` (např. `eval/error_analysis/<běh>.csv`), ať se
   neztratí – obsahuje jen ID případů a vaše poznámky, žádné texty dokumentace.

## Rychlý přehled příkazů

| příkaz | sada | co dělá |
|---|---|---|
| `make labels-stats` | vše | rozložení stupňů, kontrola labelů |
| `make eval-dev-smoke` | 10 dev | zkouška běhu, čas, tokeny |
| `make baseline-dev` | dev | zero-shot srovnávací bod |
| `make eval-dev NAME=… PREV=…` | dev | ladicí běh se srovnáním |
| `make eval-dev-replay NAME=…` | dev | přehraje uložené odpovědi s novými pravidly (bez LLM) |
| `make ablation-dev` | dev | few-shot / N běhů |
| `make baseline FINAL=1` | test | finální baseline |
| `make eval FINAL=1 [RUN=2]` | test | finální měření |
| `make ablation FINAL=1` | test | finální ablace |
