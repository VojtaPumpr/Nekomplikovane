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

50 případů (původně 100, tým zmenšil), vygenerované `make select-demo` (`scripts/select_demo_sample.py`, deterministicky, seed 2026):

- jen **train split** (`dataset/splits.csv`) – test split zůstává čistý pro evaluaci,
- všechny stupně, těžší komplikace nadvážené, aby bylo co ukazovat:

  | stupeň | 0 | I | II | IIIa | IIIb | IVa | IVb | V |
  |---|---|---|---|---|---|---|---|---|
  | ve výběru | 14 | 8 | 8 | 6 | 5 | 4 | 4 | 1 |
  | v train splitu | 202 | 52 | 38 | 21 | 18 | 10 | 7 | 1 |

  stupeň V je v train splitu jediný případ,
- uvnitř stupně se vybírá tak, aby byla vyrovnaná oddělení (17 / 17 / 16), roky (12–13)
  a operatéři (všech 18, každý 2–4 případy).

Sloupec `grade` je referenční label z `dataset/labels.csv` – jen pro kontrolu, modelu se nepředává.
Jiný výběr: `python scripts/select_demo_sample.py --size 100 --out dataset_demo/vyber_100.csv`
a pak `CASES=dataset_demo/vyber_100.csv` u make cílů.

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

### Few-shot přes IRIS Vector Search (jednou)

Analýza používá few-shot: k analyzovanému případu se z IRIS vyhledají nejpodobnější označené případy
z train splitu a vloží se do promptu jako příklady (cílí na vzácné stupně IVa/IVb). Postup odpovídá
tutoriálu InterSystems *FHIR AI Hackathon Kit – 4.1 Vector Search*: tabulka se sloupcem
`VECTOR(DOUBLE, 1024)` (`cdc.FewShotCase`), vkládání přes `TO_VECTOR(?)`, hledání
`ORDER BY VECTOR_COSINE(Embedding, TO_VECTOR(?, DOUBLE)) DESC`, ovladač `intersystems-irispython`.
Embeddingy se počítají lokálně (`sentence-transformers`, `intfloat/multilingual-e5-large` – česky),
tutoriál tuto lokální variantu uvádí jako alternativu k OpenAI embeddingům; data tak neopouštějí počítač.

```
source .venv/bin/activate
pip install sentence-transformers      # jednou; stáhne torch, model ~2 GB při prvním použití
make index-train-iris                  # 349 train případů → IRIS (nějakých 5–20 min na CPU)
```

Index obsahuje jen train split a analyzovaný případ se z příkladů vždy vylučuje (žádný únik labelu).
`make analyze-demo` bez indexu skončí s návodem; bez few-shot: `make analyze-demo NO_FEW_SHOT=1`.

### Analýza

Analýza i export běží na hostiteli v `.venv` (stejně jako evaluace): klíč je jen v proměnné
terminálu, běžící aplikace (`make up-iris`) ho nemá, takže tlačítko „Spustit analýzu“ v ní model
nevolá. `LLM_BASE_URL` a `LLM_MODEL` zůstávají v `.env` (nejsou tajné). Po skončení terminál zavři,
nebo `unset LLM_API_KEY`.

```
make analyze-demo LIMIT=5      # zkouška na 5 pacientech → zkontroluj v aplikaci
make analyze-demo              # zbytek výběru
```

- Běží `scripts/seed_test_analyses.py --real-llm --skip-existing --require-few-shot --cases …`
  nad IRIS (`STORAGE_BACKEND=iris`), výsledky se ukládají průběžně, hned jak je hotový pacient.
- **Přerušení (Ctrl+C, výpadek)**: stačí `make analyze-demo` znovu – hotoví pacienti se přeskočí.
- Paralelní pacienti: `ANALYZE_WORKERS=2` (výchozí); každý pacient = 5 běhů extrakce + medikace (`runs.n` v `backend/config.yaml`, přepis env `ANALYSIS_RUNS`).
- Odhad z dosavadních logů (`runs/llm_logs/calls.jsonl`): ~5–6 volání na pacienta, ~25 s
  a ~12 tis. vstupních / ~1,7 tis. výstupních tokenů na volání → 50 pacientů ≈ 280 volání,
  řádově 0,5–1,5 hodiny podle limitů serveru.
- Logy volání (celé prompty) jsou v `runs/llm_logs/` – nejsou v gitu a na server se nekopírují.

## 2. Export

```
make export-analyses           # → runs/export/analyzy.json
```

Soubor obsahuje jen výsledky analýz (bez klíče, bez logů), pseudonym případu a SHA-256 otisk
textu každého citovaného dokumentu.

## 3. Server – import (klíč není potřeba)

**Automaticky:** `make deploy-vps-iris` soubor pošle na server a naimportuje (`packaging/vps/README.md`).
Ruční postup níže jen pro jiné servery.

Import běží v kontejneru backendu (soubor dostane na stdin – bind mount souborů s právy `600`
v kontejneru nefunguje). Na serveru musí být nahraný **stejný** demo dataset (`make build-demo` ze stejného `dataset_demo/`).

```
scp runs/export/analyzy.json vps:mezi-radky/runs/export/analyzy.json
ssh vps
cd mezi-radky
make import-analyses DRY=1     # jen kontrola
make import-analyses
```

`make import-analyses` po úspěšném importu restartuje backend (běžící aplikace drží `app.Store`
v paměti od startu – bez restartu by importované výsledky nebyly vidět). Používá compose layout
z `IRIS_COMPOSE` (env > `.env` > default `-f docker-compose.yml -f docker-compose.iris.yml`);
na VPS ho `deploy-iris.sh` zapíše jako `--profile iris`. Jiný compose: nastav `IRIS_COMPOSE="-f … -f …"`,
nebo spusť skript v běžícím backendu: `docker compose cp analyzy.json backend:/app/data/` a
`docker compose exec backend python /app/scripts/import_analyses.py /app/data/analyzy.json` + restart.

Import (`scripts/import_analyses.py`):

- najde hospitalizaci podle ID, a když se ID liší, podle pseudonymu (ID ve výsledku přepíše),
- **odmítne** výsledek, když se text citovaného dokumentu liší (citace by ukazovaly vedle – pravidlo 2),
- výsledek uloží stejně jako dokončená analýza (app store + FHIR) a založí `done` job –
  pacient je v aplikaci „analyzovaný“ a statistiky (blok Clavien–Dindo) ho započtou,
- je opakovatelný: už naimportované výsledky přeskočí.

## 4. Few-shot na serveru (pro nové analýzy) – automaticky

Zobrazení naimportovaných výsledků few-shot nepotřebuje. Pro **nové** analýzy na serveru se few-shot
zapne a naplní sám, ručně se nic nespouští:

1. **Deploy** (`packaging/vps/fewshot-env.sh`, volá ho `deploy-iris.sh`/`deploy.sh`): když serverový `.env`
   ještě nemá `FEWSHOT`, úložiště je IRIS a server má ≥ 8 GB RAM, zapíše `FEWSHOT=1` (málo RAM → `FEWSHOT=0`;
   úložiště není IRIS → nic nezapisuje, aby FEWSHOT=0 po přepnutí na IRIS nezůstal navždy).
   Existující řádek `FEWSHOT` v `.env` nemění (ruční přepnutí).
2. **Build image** s `FEWSHOT=1` přidá CPU torch + `sentence-transformers` (~1 GB, bez CUDA).
3. **Start backendu** (`scripts/ensure_fewshot_index.py` na pozadí): když je few-shot index v IRIS
   prázdný, naplní ho z train splitu (`dataset/` v image) – jednou na databázi, další starty ho
   přeskočí. Model e5 se stáhne do volume `app-data` (`HF_HOME`). API mezitím běží, analýzy
   spuštěné před dokončením jdou bez few-shot. Průběh: `docker compose logs backend | grep few-shot`.

Ruční varianty (není potřeba): `make index-train-docker`, kontrola `make few-shot-check`
(„few-shot OK, index: 349 případů“).

## 5. Klíč na serveru pro nové analýzy (Claude)

`make deploy-vps` **nekopíruje `.env`** (od 2026-11-28) – serverový `.env` se upravuje jen na serveru:

```
ssh vps
nano ~/mezi-radky/.env
  LLM_API_KEY=<klíč z platform.claude.com>
  LLM_BASE_URL=https://api.anthropic.com/v1/
  LLM_MODEL=claude-haiku-5-5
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
