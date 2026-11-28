# Analýzy demo pacientů skutečným modelem (lokálně → server)

Cíl: u vybraných demo pacientů (`dataset_demo/`, smyšlené identity) mít v aplikaci na serveru
**skutečné výstupy LLM** (komplikace, stupeň Clavien–Dindo, citace), aniž by se na server
dostal osobní klíč vývojáře.

```
 lokálně (klíč v .env, nikam neodchází)              server (bez klíče)
 ───────────────────────────────────────             ─────────────────────────────
 IRIS ← make load-demo                                IRIS ← make load-demo (stejná data)
 make analyze-demo  → výsledky v IRIS
 make export-analyses → runs/export/analyzy.json  ──scp──►  make import-analyses
```

Klíč (např. Anthropic) se na server dává až pro **nové** analýzy – jen do `.env` na serveru.

## Výběr pacientů: `dataset_demo/vyber_analyzy.csv`

100 případů, vygenerované `make select-demo` (`scripts/select_demo_sample.py`, deterministicky, seed 2026):

- jen **train split** (`dataset/splits.csv`) – test split zůstává čistý pro evaluaci,
- všechny stupně, těžší komplikace nadvážené, aby bylo co ukazovat:

  | stupeň | 0 | I | II | IIIa | IIIb | IVa | IVb | V |
  |---|---|---|---|---|---|---|---|---|
  | ve výběru | 30 | 16 | 15 | 12 | 10 | 9 | 7 | 1 |
  | v train splitu | 202 | 52 | 38 | 21 | 18 | 10 | 7 | 1 |

  stupeň V je v train splitu jediný případ,
- uvnitř stupně se vybírá tak, aby byla vyrovnaná oddělení (34 / 34 / 32), roky (25 × 4)
  a operatéři (všech 18, každý 4–7 případů).

Sloupec `grade` je referenční label z `dataset/labels.csv` – jen pro kontrolu, modelu se nepředává.
Jiný výběr: `python scripts/select_demo_sample.py --size 50 --out dataset_demo/vyber_50.csv`
a pak `CASES=dataset_demo/vyber_50.csv` u make cílů.

## 1. Lokálně – analýza s vlastním klíčem

Předpoklady: běží IRIS s demo daty a aplikace nad ní.

```
git pull
make docker-up                 # IRIS
make build-demo                # jen poprvé / po změně dataset_demo
make load-demo FORCE=1         # 500 demo pacientů
make up-iris                   # aplikace (http://localhost:8080)
```

Klíč **nepatří do `.env`** (tam ho přečte každý kontejner i běžící aplikace). Stejně jako u evaluací
(`documentation/testovani.md`) leží v souboru jen pro tebe a exportuje se jen v jednom terminálu:

```
mkdir -p ~/api_keys && chmod 700 ~/api_keys          # jednou; klíč do ~/api_keys/cuni_litellm
chmod 600 ~/api_keys/cuni_litellm
export LLM_API_KEY="$(cat ~/api_keys/cuni_litellm)"  # jen v terminálu, kde pouštíš analýzu
```

`make analyze-demo` předá klíč jen jednorázovému kontejneru s analýzou (`-e LLM_API_KEY` – hodnota
není v příkazové řádce, v `.env` ani v image) a kontejner po doběhnutí zanikne. Běžící aplikace
(`make up-iris`) klíč nemá, takže tlačítko „Spustit analýzu“ v ní model nevolá. `LLM_BASE_URL`
a `LLM_MODEL` zůstávají v `.env` (nejsou tajné). Po skončení terminál zavři, nebo `unset LLM_API_KEY`.

```
make analyze-demo LIMIT=5      # zkouška na 5 pacientech → zkontroluj v aplikaci
make analyze-demo              # zbytek výběru
```

- Běží v kontejneru backendu (`scripts/seed_test_analyses.py --real-llm --skip-existing --cases …`),
  výsledky se ukládají do IRIS průběžně, hned jak je hotový pacient.
- **Přerušení (Ctrl+C, výpadek)**: stačí `make analyze-demo` znovu – hotoví pacienti se přeskočí.
- Paralelní pacienti: `ANALYZE_WORKERS=2` (výchozí); každý pacient = 5 běhů extrakce + medikace.
- Odhad z dosavadních logů (`runs/llm_logs/calls.jsonl`): ~5–6 volání na pacienta, ~25 s
  a ~12 tis. vstupních / ~1,7 tis. výstupních tokenů na volání → 100 pacientů ≈ 550 volání,
  řádově 1–3 hodiny podle limitů serveru.
- Kontejner nemá připojené žádné složky vývojáře (soubory s právy `600` by v něm nemusely být
  čitelné): výběr dostane na stdin, export posílá na stdout. Logy volání (celé prompty) proto
  zůstávají jen v kontejneru a s ním zaniknou – výsledky jsou v IRIS.

## 2. Export

```
make export-analyses           # → runs/export/analyzy.json
```

Soubor obsahuje jen výsledky analýz (bez klíče, bez logů), pseudonym případu a SHA-256 otisk
textu každého citovaného dokumentu.

## 3. Server – import (klíč není potřeba)

Na serveru musí být nahraný **stejný** demo dataset (`make build-demo` ze stejného `dataset_demo/`).

```
scp runs/export/analyzy.json vps:mezi-radky/runs/export/analyzy.json
ssh vps
cd mezi-radky
make import-analyses DRY=1     # jen kontrola
make import-analyses
```

`make import-analyses` předpokládá aplikaci nad IRIS ve tvaru `docker-compose.iris.yml`; pokud
server používá jiné compose soubory, nastav `IRIS_COMPOSE="-f … -f …"`, nebo spusť skript
v běžícím backendu: `docker compose cp analyzy.json backend:/app/data/` a
`docker compose exec backend python /app/scripts/import_analyses.py /app/data/analyzy.json`.

Import (`scripts/import_analyses.py`):

- najde hospitalizaci podle ID, a když se ID liší, podle pseudonymu (ID ve výsledku přepíše),
- **odmítne** výsledek, když se text citovaného dokumentu liší (citace by ukazovaly vedle – pravidlo 2),
- výsledek uloží stejně jako dokončená analýza (app store + FHIR) a založí `done` job –
  pacient je v aplikaci „analyzovaný“ a statistiky (blok Clavien–Dindo) ho započtou,
- je opakovatelný: už naimportované výsledky přeskočí.

## 4. Klíč na serveru pro nové analýzy (Claude)

`make deploy-vps` **nekopíruje `.env`** (od 2026-11-28) – serverový `.env` se upravuje jen na serveru:

```
ssh vps
nano ~/mezi-radky/.env
  LLM_API_KEY=<klíč z platform.claude.com>
  LLM_BASE_URL=https://api.anthropic.com/v1/
  LLM_MODEL=claude-sonnet-5-5
  LLM_SERVER_TYPE=anthropic
  LLM_MAX_TOKENS=16000
docker compose up -d backend   # načte nový .env
```

`LLM_SERVER_TYPE=anthropic`: OpenAI-kompatibilní rozhraní Claude přijímá jen striktní
`json_schema` (s vlastními omezeními schématu) a odmítá `json_object` i teplotu < 1 u novějších
modelů. Klient proto pro Claude neposílá `response_format`, `temperature` ani `seed` a spoléhá na
prompt, vytažení JSON z odpovědi a validační opakování (`max_retries`). Pět běhů se tak liší
výchozí teplotou modelu. Nastav v konzoli Anthropic limit útraty.

Výsledky z různých modelů (gpt-oss lokálně, Claude na serveru) se v aplikaci liší v poli „model“
u analýzy – pro demo to nevadí.

## Testy

- `backend/tests/integration/test_export_import_analyses.py` – export → import do čistého úložiště,
  opakovaný import, odmítnutí změněného textu, párování podle pseudonymu.
- `backend/tests/unit/test_llm_client.py::test_anthropic_server_type_omits_temperature_and_response_format`.
