# Komplikace mezi řádky – #HACKJAKBRNO 2026, výzva 04

Webová aplikace pro lékaře: z hospitalizační dokumentace (XML → HL7 FHIR R4 v InterSystems IRIS) pomocí LLM najde **pooperační komplikace**, ohodnotí je na škále **Clavien–Dindo**, doloží je **doslovnými citacemi** s přesnou pozicí v originálním textu a nechá lékaře návrh **potvrdit, zamítnout nebo změnit**. Každá změna je nová verze (FHIR `Observation` + `Provenance`), původní výstup AI se nikdy nepřepisuje.

| Část | Kde | Popis |
|---|---|---|
| Parser XML → FHIR | `src/xml_parser/` | bezztrátový převod datasetu do FHIR R4 (kolega), viz `documentation/xml-format.md` |
| LLM modul `cdc_harness` | `backend/cdc_harness/` | segmentace, extrakce × N běhů, ověření citací, pravidla CDC, agregace a jistota, farmakoterapie, few-shot, evaluace – viz **`documentation/llm_modul.md`** |
| Backend API | `backend/app/` | FastAPI `/api/v1`, JWT, role (lékař, personál, pacient, admin), review, časová osa, importy, analýzy na pozadí |
| Úložiště | `backend/storage/` | rozhraní + `memory` (testy, demo, JSON perzistence) a `iris` (FHIR REST + SQL `VECTOR`) |
| Frontend | `frontend/` | React + TypeScript, responzivní (desktop i mobil), PWA; platformně nezávislé jádro `src/core` pro budoucí mobilní aplikaci |
| Dokumentace | `documentation/` | zadání, `AGENTS.md`, `PROGRESS.md`, `DECISIONS.md`, `llm_modul.md` |

## Rychlý start (bez Dockeru, bez LLM klíče)

Potřeba: Python 3.11+, Node 20+.

```bash
make install          # pip install -r backend/requirements.txt && npm ci ve frontend/
cp .env.example .env  # volitelně: LLM_API_KEY, JWT_SECRET
make seed             # demo data (7 smyšlených pacientů, výsledky analýz ze syntetických fixtures)
make dev-backend      # http://localhost:8000  (OpenAPI: /docs)
make dev-frontend     # http://localhost:5173
```

Demo uživatelé (heslo `demo`, lze změnit v `.env`): `lekar`, `lekar2` (lékaři), `sestra` (personál – jen čtení), `pacient` (vidí jen sebe a jen potvrzené komplikace), `admin`.

Demo pacienti (všechny osobní údaje jsou **smyšlené**, rodná čísla začínají `99`), napojení na případy datasetu:

| Pacient | Případ | Co ukazuje |
|---|---|---|
| Jana Nováková | SYN-0001 | komplikace I potvrzená lékařem, alergie PNC, souhlasy |
| Petr Dvořák | SYN-0004 + SYN-0006 | IIIa (absces, CT drenáž v LA) + předchozí hospitalizace bez komplikací |
| Marie Svobodová | SYN-0003 | bez komplikací (zelené pole) |
| Josef Černý | SYN-0010 | jistá II + **suspektní IIIb** (žlutá, „II, suspektně IIIb“) |
| Eva Procházková | SYN-0002 | IVa (renální selhání, ORIM, CVVHDF) |
| Karel Veselý | SYN-0005 | analýza neproběhla („Analýza nedostupná“, „Spustit analýzu“) |
| Alena Horáková | SYN-0009 | I (paralytický ileus) |

## Celé demo v Dockeru

```bash
make up                                  # backend + frontend → http://localhost:8080
docker compose --profile iris up -d      # navíc IRIS for Health (FHIR server)
```

IRIS samostatně (setup kolegy podle FHIR AI Hackathon Kitu): `make docker-up`, nahrání dat parseru `make build && make load`, ověření `STORAGE_BACKEND=iris make iris-check`, kontraktní testy `make test-iris`. Aplikace přepne úložiště na IRIS přes `STORAGE_BACKEND=iris` v `.env`.

### Aplikace nad IRIS s reálnými daty

Když chceš, aby `make up` aplikace běžela nad IRIS z `make docker-up` (a viděla data nahraná přes `make load`), použij override `docker-compose.iris.yml`:

```bash
make build          # XML → out/fhir; reálný dataset: make build DATASET=/cesta/k/datasetu
make docker-up      # IRIS + FHIR endpoint na http://localhost:52773/fhir/r4
make load           # nahraje out/fhir do IRIS
make up-iris        # backend + frontend → http://localhost:8080, STORAGE_BACKEND=iris
```

`make load` nahrává paralelně (`LOAD_WORKERS`, default 8) a je idempotentní: případy,
jejichž pacient už v IRIS existuje, přeskočí. Přerušený load tak stačí spustit znovu
a pokračuje jen chybějícími; přenačtení všeho vynutí `make load FORCE=1`.

`make up-iris` spustí jen aplikaci; backend se k IRIS připojí přes `host.docker.internal`
(na Linuxu díky `extra_hosts: host.docker.internal:host-gateway`). Při prvním startu se
založí pouze demo uživatelské účty – pacienti a dokumenty se čtou z IRIS FHIR, takže
v seznamu jsou reálná data. Demo pacienty do IRIS nedoporučujeme míchat; pokud je
přesto chceš, spusť `STORAGE_BACKEND=iris make seed` (nebo `make seed` před `make up-iris`).

Úklid: `make down` (aplikace) a `make docker-down` (IRIS, data zůstávají ve volume).

### Čistý restart IRIS s daty přímo z parseru

Celé jedním příkazem: `make renew_all` – čistá IRIS → build z `dataset/synthetic` → load → jeden testovací lékař → aplikace. Ekvivalent ručně:

```bash
make reset-iris                 # smaže volume a spustí čistý IRIS + FHIR server (ptá se na potvrzení; YES=1 bez dotazu)
make build DATASET=dataset/synthetic
make load                       # 500 případů / 39 096 entry, ~40 s
make seed-doctor                # jediné konto: lekar / demo (bez demo pacientů)
make up-iris
```

`make seed-doctor` založí jen testovacího lékaře `lekar`; pacienti a dokumenty se čtou z IRIS FHIR.
`make seed-users` naopak založí všech pět demo účtů (`lekar`, `lekar2`, `sestra`, `pacient`, `admin`).
Účty jsou uložené v IRIS (`app.Store`, namespace `FHIRSERVER`), takže restart kontejneru je nesmaže –
zmizí až s volume při `make reset-iris`.

## Desktopová aplikace (Electron)

Frontend lze spustit i jako desktopovou appku. Electron zabalí **jen zbuilděný
frontend** (bez Python backendu), servíruje ho lokálně a `/api` proxuje na běžící
backend – default `http://localhost:8000` (Docker `make up` nebo `make dev-backend`).
Balení je celé v `packaging/desktop/` – detaily v
[`packaging/desktop/README.md`](packaging/desktop/README.md).

```bash
make desktop-install   # npm deps frontendu + Electronu
make up                # backend (nebo make dev-backend)
make desktop-dev       # zbuildí frontend a spustí Electron
make desktop-build     # AppImage/deb/NSIS/DMG podle platformy → packaging/desktop/dist/
```

Jiný backend se předá přes `make desktop-dev DESKTOP_API_URL=http://host:8000`
(u nainstalované appky proměnnou prostředí). Push tagu `v*` navíc zbuildí
instalátory pro Linux/Windows/macOS a přiloží je k GitHub Release
(`.github/workflows/release-desktop.yml`; výchozí API URL je zatím
`http://localhost:8000` s TODO na produkční adresu). Alternativy jsou PWA instalace
z prohlížeče (bez offline startu) nebo Tauri (menší binárka, ale vyžaduje Rust);
srovnání je v README balení.

## Klíč k LLM bráně

Do `.env` (nikdy do repozitáře):

```
LLM_API_KEY=<klíč>
LLM_BASE_URL=https://litellm.hpc.cuni.cz/v1
LLM_MODEL=gpt-oss-120b-local
LLM_MODE=auto
```

S klíčem backend analyzuje skutečným modelem (tlačítko „Spustit analýzu“ / import XML). Bez klíče (`LLM_MODE=auto|fake`) se použijí uložené syntetické odpovědi – funguje jen pro demo případy. Lokální model: nastav `server_type` v `backend/config.yaml` (`vllm`, `ollama`, `llamacpp`) a `LLM_BASE_URL`.

## Import XML

Lékař nebo admin: menu uživatele → **Importovat XML** (nebo `POST /api/v1/imports`). Originál se uloží beze změny do `data/imports/`, převede parserem do FHIR, uloží a na pozadí se spustí analýza. Název souboru musí začínat pseudonymem (`SYN-0001_…xml`).

## Evaluace (spouští člověk s klíčem)

```bash
make labels-stats     # rozložení tříd v train/test (dataset/splits.csv)
make index-train      # few-shot index z train splitu (stáhne embedding model e5)
make baseline         # zero-shot baseline → runs/baseline_test
make eval             # pipeline na test splitu → runs/eval_test/report.md (srovnání s baseline)
make ablation         # full vs. bez few-shot vs. N = 1
```

Bez klíče lze ověřit, že vše běží: `cd backend && python -m cdc_harness eval --split test --fake-llm tests/fixtures/llm --fake-embedder`.

## Testy

```bash
make test        # parser (unittest) + backend (pytest) + frontend (tsc + vitest) – bez IRIS, sítě a stahování modelů
make test-e2e    # Playwright (desktop + mobil): login → hledání → hvězdička → detail → citace → zvýraznění → potvrzení
make test-iris   # kontraktní testy úložiště proti běžící IRIS
```

## Parser XML → FHIR (kolega)

```bash
make parse     # XML -> out/canonical.jsonl
make build     # XML -> out/fhir/*.json, out/report.json, out/report.md
make validate  # strukturální validace out/fhir
make stats     # počty dokumentů a Itemů
make spec      # kontrola/aktualizace spec souborů
```

Parser načte všechny atributy a `Metadata/Item`, nic nedoplňuje fallbackem, `Content` ukládá přesně (podrobně `documentation/xml-format.md`). Bundle používají `PUT`, opakované nahrání nevytváří duplicity.

## Mobilní aplikace (plán)

Webová aplikace je responzivní (pod 768 px: vysouvací seznam pacientů, karty místo tabulky, jednosloupcová časová osa) a má PWA manifest. Pro nativní aplikaci (např. React Native / Expo) je připraveno:

- `frontend/src/core/` – čistý TypeScript bez DOM/Reactu: typy generované z OpenAPI (`make openapi`), `ApiClient` nad `fetch`, doménová logika (texty stupňů, časová osa, seskupení léků, zvýraznění citací). Test `core-purity` hlídá, že sem nepronikne web-only kód.
- `frontend/src/hooks/` – React Query hooky, použitelné i v React Native.
- API je bezstavové s Bearer tokenem (žádné cookies), token se ukládá přes rozhraní `TokenStore`.

## Nepřekročitelná pravidla

Testy nevolají skutečné LLM ani síť · originální text dokumentů se nemění · klinická data se nemažou · žádné klíče v repozitáři · dataset se nemění · syntetická data jsou označená · osobní údaje v demu jsou smyšlené · logo FN Brno dodá tým (`frontend/public/logo.svg`, do té doby textový placeholder). Podrobně `documentation/AGENTS.md`.
