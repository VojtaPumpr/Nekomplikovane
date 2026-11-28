# Komplikace mezi řádky – #HACKJAKBRNO 2026, výzva 04

Webová aplikace pro lékaře: z hospitalizační dokumentace (XML → HL7 FHIR R4 v InterSystems IRIS) pomocí LLM najde **pooperační komplikace**, ohodnotí je na škále **Clavien–Dindo**, doloží je **doslovnými citacemi** s přesnou pozicí v originálním textu a nechá lékaře návrh **potvrdit, zamítnout nebo změnit**. Každá změna je nová verze (FHIR `Observation` + `Provenance`), původní výstup AI se nikdy nepřepisuje.

| Část | Kde | Popis |
|---|---|---|
| Parser XML → FHIR | `src/xml_parser/` | bezztrátový převod datasetu do FHIR R4 (kolega), viz `documentation/xml-format.md` |
| LLM modul `cdc_harness` | `backend/cdc_harness/` | segmentace, extrakce × N běhů, ověření citací, pravidla CDC, agregace a jistota, farmakoterapie, few-shot, evaluace – viz **`documentation/llm_modul.md`** |
| Backend API | `backend/app/` | FastAPI `/api/v1`, JWT, role (lékař, personál, pacient, admin), review, časová osa, importy, analýzy na pozadí |
| Úložiště | `backend/storage/` | rozhraní + `memory` (testy, demo, JSON perzistence) a `iris` (FHIR REST + SQL `VECTOR`) |
| Frontend | `frontend/` | React + TypeScript, responzivní (desktop i mobil), PWA; platformně nezávislé jádro `src/core` |
| Android aplikace | `packaging/android/` | samostatný mobilní frontend v tenkém WebView shellu, režim vizity (pokoje, pacienti, plán z Epikrízy), APK |
| Statistiky pro vedení | `backend/app/services/stats/`, `frontend/src/pages/StatsPage.tsx` | ukazatel KZP VUK_CHI_003_21 (90denní mortalita po resekci pankreatu) – tabulka „Porovnání výstupů dle oddělení“ pro roli vedení, viz **`documentation/statistiky_vedeni.md`** |
| Demo dataset | `dataset_demo/`, `scripts/make_demo_dataset.py` | 500 případů se **smyšlenými** jmény, RČ, daty 2022–2025, odděleními a lékaři – `make build-demo && make load-demo`, viz **`documentation/demo_dataset.md`** |
| Analýzy demo pacientů | `make analyze-demo`, `export-analyses`, `import-analyses` | 100 vybraných pacientů analyzovat lokálně vlastním klíčem a výsledky přenést na server bez klíče – **`documentation/analyzy_demo.md`** |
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

Demo uživatelé (heslo `demo`, lze změnit v `.env`): `lekar`, `lekar2` (lékaři), `sestra` (personál – jen čtení), `pacient` (vidí jen sebe a jen potvrzené komplikace), `admin`, `vedeni` (vedení nemocnice – jen agregované statistiky, viz `documentation/statistiky_vedeni.md`).

Demo pacienti (všechny osobní údaje jsou **smyšlené**, rodná čísla začínají `99`), napojení na případy datasetu:

| Pacient | Případ | Co ukazuje |
|---|---|---|
| Jana Nováková | SYN-0001 | komplikace I potvrzená lékařem, alergie PNC, souhlasy |
| Petr Dvořák | SYN-0004 + SYN-0006 | IIIa (absces, CT drenáž v LA) + předchozí hospitalizace bez komplikací |
| Marie Svobodová | SYN-0012 | bez komplikací (zelené pole) |
| Josef Černý | SYN-0010 | jistá II + **suspektní IIIb** (žlutá, „II, suspektně IIIb“) |
| Eva Procházková | SYN-0002 | IVa (renální selhání, ORIM, CVVHDF) |
| Karel Veselý | SYN-0005 | analýza neproběhla („Analýza nedostupná“, „Spustit analýzu“) |
| Alena Horáková | SYN-0272 | I (paralytický ileus) |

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

### Čistý restart IRIS – demo (train) vs test showcase

Demo stojí na **train** splitu, test zůstává čistý pro evaluaci (viz `documentation/DECISIONS.md`):

`renew_demo` a `renew_test` jsou **inkrementální** – porovnají fingerprinty vstupů
(`dataset/`, labely, split, generátor fixtures) a stav IRIS (jaké pacienty obsahuje),
a přeskočí kroky, které by nic nezměnily:

```bash
make renew_demo                 # demo nad train splitem (první běh po resetu ~2 min)
make renew_demo                 # opakování beze změny ~10 s (jen start aplikace)
make renew_test ALLOW_TEST_SHOWCASE=1  # test showcase (151 případů, label-derived fixtures – NENÍ evaluace)
make renew_all                  # všech 500 případů, vynutí plný reset
```

> **Pozor:** výsledky analýz v demu (`renew_demo`, `make seed`) **nejsou výstup modelu** – jsou to syntetické fixtures odvozené z labelů / ručně napsané. Neprezentovat je jako přesnost klasifikace; tu měří jen `make eval`.
> `make renew_test` (a cokoli se `SPLIT=test`) bez `ALLOW_TEST_SHOWCASE=1` skončí chybou: testové případy se do aplikace nenahrávají, dokud neproběhne finální evaluace – jinak by je tým viděl i s „odpověďmi“ a test by přestal být nezávislý.

Co se kdy spustí:

- **reset IRIS** – jen když FHIR neběží, je prázdný, nebo obsahuje jiný split (přepnutí
  train ↔ test vyžaduje smazat volume; samotná instalace FHIR serveru je nejdražší krok).
- **fixtures / build** – jen při změně `labels.csv`, `splits.csv`, XML nebo kódu parseru.
- **load** – jen při změně buildu; `FORCE=1` se použije automaticky, jen když se data
  skutečně změnila.
- **analýzy** – při nezměněných fixtures jen doplní chybějící (`--skip-existing`).

Ruční (vynucená) varianta:

```bash
make reset-iris                 # smaže volume a spustí čistý IRIS + FHIR server (YES=1 bez dotazu)
make reset-patients             # smaže jen pacienty a jejich dokumenty/analýzy; účty zůstanou (DRY_RUN=1 jen spočítá)
make fixtures-split SPLIT=train # syntetické fixtures s doslovnými citacemi z XML (llm_train/)
make build-split SPLIT=train    # jen případy ze dataset/splits.csv
make load FORCE=1               # nahrát / přepsat data v IRIS
make seed-doctor                # jediné konto: lekar / demo
make seed-split-analyses        # analýzy s citacemi (FakeLLMClient, bez LLM klíče)
make up-iris
```

Analýzy při seedování běží v `fast` režimu (1 běh); `make renew_demo SEED_ANALYSIS_MODE=full`
použije 5 běhů jako produkce.

`make seed-doctor` založí jen testovacího lékaře `lekar`; pacienti a dokumenty se čtou z IRIS FHIR.
`make seed-users` naopak založí všech pět demo účtů (`lekar`, `lekar2`, `sestra`, `pacient`, `admin`).
Účty jsou uložené v IRIS (`app.Store`, namespace `FHIRSERVER`), takže restart kontejneru je nesmaže –
zmizí až s volume při `make reset-iris`.

Fixtures v `backend/tests/fixtures/llm_train/` a `llm_test/` jsou generované (`_synthetic: true`)
a negitované – kdykoli je lze znovu vytvořit. `llm_test` obsahuje data odvozená z labelů test
splitu, takže se nesmí použít pro měření (`make eval`).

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

## Android aplikace (režim vizity)

Samostatná aplikace pro telefon: přihlášení, pacienti seskupení podle posledního
`Pobyt:` z nejnovější Epikrízy a detail pacienta s výchozím posledním dnem a
otevřeným `Plán:` (D+max). Je to tenký Java WebView shell + vlastní HTML/CSS/JS
frontend, takže nepotřebuje Node ani React Native a mluví přímo s backendem.

```bash
make android-apk       # APK → packaging/android/dist/komplikace-mezi-radky-debug.apk
make android-waydroid  # nejmenší VANILLA obraz, telefonní okno, instalace a start
```

Bez `ANDROID_HOME` si první build stáhne Android SDK 35 do
`packaging/android/.android-sdk/` (jednorázově, cca 300 MB).

Adresa backendu se zapéká přes `ANDROID_API_BASE_URL` a jde změnit v aplikaci (⚙).
Push tagu `v*` nebo ruční spuštění workflow zbuildí APK
(`.github/workflows/android-apk.yml`). Detaily:
[`packaging/android/README.md`](packaging/android/README.md).

## Klíč k LLM bráně
## Klíč k LLM bráně UK a test se skutečným modelem (krok po kroku)

Ověřeno na Linuxu s bránou `https://litellm.hpc.cuni.cz/v1` a modelem `gpt-oss-120b-local`. Každý člen týmu používá **vlastní** klíč – útrata tokenů je dohledatelná ke konkrétnímu uživateli.

**Pravidla pro klíč:** nikdy do repozitáře, do `.env`, do `config.yaml`, do chatu s AI ani do terminálu, který ovládá AI agent (Devin, Copilot, Cline, Claude…). Klíč je jen v souboru mimo projekt a v proměnné prostředí jednoho terminálu. `LLM_API_KEY=` v `.env` zůstává **prázdné**.

### 0. Získání klíče (jednou)

Přihlas se přes CAS do [OpenWebUI](https://openwebui.hpc.cuni.cz/), klíč LiteLLM ti přijde e-mailem na univerzitní adresu. Podrobnosti: <https://www.hpc.cuni.cz/chimera/litellm/>.

### 1. Instalace (jednou)

```bash
cd ~/mezi_radky_hledej_drozdi
python3 -m venv .venv            # .venv je v .gitignore
source .venv/bin/activate        # na začátku řádku se objeví (.venv)
make install                     # pip install -r backend/requirements.txt + npm ci ve frontend/
cp -n .env.example .env          # pokud .env ještě nemáš; LLM_API_KEY nech prázdné
```

### 2. Uložení klíče mimo projekt (jednou)

```bash
mkdir -p ~/api_keys && chmod 700 ~/api_keys
read -rs K && printf '%s' "$K" > ~/api_keys/cuni_litellm && unset K
chmod 600 ~/api_keys/cuni_litellm
```

Po spuštění řádku s `read` terminál jen čeká – **vlož klíč** (Ctrl+Shift+V) a stiskni **Enter**. Nic se nezobrazí (ani hvězdičky) a klíč se neuloží do historie. Kontrola bez zobrazení klíče:

```bash
wc -c ~/api_keys/cuni_litellm    # nenulový počet znaků
```

Složku `~/api_keys` nepřipojuj žádnému AI agentovi.

### 3. Demo data (bez klíče)

V terminálu **se zapnutým venv, ale bez klíče** (demo výsledky se berou z uložených syntetických odpovědí):

```bash
cd ~/mezi_radky_hledej_drozdi && source .venv/bin/activate
echo "${LLM_API_KEY:-není nastaven}"   # má vypsat „není nastaven“
make seed                              # uloží se do data/store/
```

### 4. Terminál s klíčem

Otevři **nový obyčejný terminál** (ne terminál v IDE ovládaný agentem):

```bash
cd ~/mezi_radky_hledej_drozdi && source .venv/bin/activate
export LLM_API_KEY="$(cat ~/api_keys/cuni_litellm)"   # do historie jde jen tento příkaz, ne klíč
export PYTHONPATH="$PWD/src:$PWD/backend"
```

Všechny další kroky s LLM spouštěj v tomto terminálu. `make` cíle si `PYTHONPATH` nastavují samy, ruční příkazy `python3 -m cdc_harness …` ho potřebují.

### 5. Ověření klíče a sítě

```bash
curl -s -H "Authorization: Bearer $LLM_API_KEY" https://litellm.hpc.cuni.cz/v1/models | grep -o '"id": *"[^"]*"'
```

- V seznamu musí být `"id":"gpt-oss-120b-local"` (výchozí model projektu, běží na infrastruktuře UK).
- `401` / prázdný výstup → špatný klíč. Spojení se nenaváže → zkontroluj síť (případně síť UK / VPN).

### 6. První analýza jednoho případu

Rychlý režim (1 běh, teplota 0, bez few-shot), trvá cca 1–2 minuty:

```bash
mkdir -p runs
python3 -m cdc_harness classify --case SYN-0001 --mode fast --no-few-shot --out runs/syn1_fast.json
```

Očekávaný výsledek: `"grade": "I"`, komplikace „nauzea a zvracení, opětovně zavedena NGS“ kolem `onset_day: 5`, ve `version.model` je `gpt-oss-120b-local`, v `usage` nenulové tokeny. Label v `dataset/labels.csv` je také `I`.

Plný režim (5 běhů, hlasování, jistota), trvá několik minut:

```bash
python3 -m cdc_harness classify --case SYN-0001 --no-few-shot --out runs/syn1_full.json
```

Když volání LLM selže, důvod (bez textů pacientů) vypíše:

```bash
tail -1 runs/llm_logs/calls.jsonl | python3 -c "import json,sys; print(json.load(sys.stdin)['error'])"
```

### 7. Aplikace se skutečným modelem

```bash
# terminál s klíčem (krok 4):
make dev-backend                 # http://localhost:8000, OpenAPI na /docs
# druhý terminál (klíč nepotřebuje):
cd ~/mezi_radky_hledej_drozdi && make dev-frontend   # http://localhost:5173
```

1. Přihlas se jako `lekar` / `demo`.
2. Otevři pacienta **Karel Veselý** (SYN-0005, zatím bez analýzy) → **Spustit analýzu**.
3. Ověř, že běží skutečný model – počet řádků logu musí růst:
   ```bash
   wc -l runs/llm_logs/calls.jsonl
   ```
   Pokud neroste, backend běží v terminálu bez klíče a `LLM_MODE=auto` tiše použil uložené fixtures – zastav ho a spusť znovu v terminálu z kroku 4.

### 8. Evaluace

Postup je v **`documentation/testovani.md`**. Ladí se na dev sadě (50 případů z trainu), test se spouští jen jednou na konci:

```bash
make eval-dev-smoke   # 10 dev případů, rychlý režim – ověří běh, čas a tokeny
make baseline-dev     # zero-shot baseline na dev
make eval-dev NAME=v1 # celá pipeline na dev → runs/<datum>_dev_v1/report.md + errors.csv
```

Few-shot navíc potřebuje lokální embedding model (stahuje se, klíč nepotřebuje):

```bash
pip install sentence-transformers
make index-train
```

### 9. Po práci

```bash
unset LLM_API_KEY     # nebo zavři terminál
git status            # nesmí obsahovat .env ani runs/
```

`runs/llm_logs/calls.jsonl` obsahuje **celé texty dokumentace** posílané modelu (klíč ne). Je v `.gitignore`; u skutečných dat FN Brno s ním zacházej jako s citlivými daty.

### Jiný model nebo lokální server

Model změníš proměnnou `LLM_MODEL` (názvy přesně podle výpisu z kroku 5), adresu `LLM_BASE_URL`. Pro lokální server nastav `server_type` v `backend/config.yaml` (`vllm`, `ollama`, `llamacpp`). Modely `claude-*` na bráně jsou jen pro testování a data jdou k externímu poskytovateli – **nepoužívat se skutečnými daty pacientů**.

## Zobrazení běžící aplikace kolegovi (lokální síť)

Frontend (Vite) přeposílá `/api` na backend na `localhost:8000`, takže stačí zpřístupnit jen frontend – backend zůstane dostupný jen z tvého počítače.

**Terminál 1 – backend** (venv + klíč; bez klíče jedou analýzy na uložených odpovědích):

```bash
cd ~/mezi_radky_hledej_drozdi && source .venv/bin/activate
export LLM_API_KEY="$(cat ~/api_keys/cuni_litellm)"
make dev-backend
```

**Terminál 2 – frontend** (nepotřebuje venv ani klíč):

```bash
cd ~/mezi_radky_hledej_drozdi/frontend && npx vite --host
```

Vite vypíše adresy, např.:

```
➜  Local:   http://localhost:5173/
➜  Network: http://10.25.126.117:5173/    ← tuto pošli kolegovi
➜  Network: http://172.18.0.1:5173/       ← síť Dockeru, kolegovi nefunguje
```

Kolega otevře adresu `Network` z lokální sítě (ne `172.x` – to je Docker) a přihlásí se např. `lekar` / `demo`.

Když se stránka nenačte:

- kolega musí být ve **stejné síti** (Wi-Fi / LAN),
- povol port ve firewallu: `sudo ufw allow 5173/tcp`,
- školní sítě (eduroam) často nedovolí spojení mezi počítači → použijte soukromý tunel **Tailscale** (oba ve stejné tailnet, kolega otevře `http://<tvoje-tailscale-IP>:5173`).

Důležité:

- Analýzy spuštěné kolegou („Spustit analýzu“) běží přes **tvůj** klíč – útrata jde za tebou. Že běží skutečný model, ověříš růstem `wc -l runs/llm_logs/calls.jsonl`.
- Veřejné tunely (ngrok, cloudflared) nepoužívat – demo hesla jsou `demo` a `JWT_SECRET` má výchozí hodnotu.
- Se **skutečnými daty FN Brno** aplikaci po síti nesdílet, dokud nezměníte hesla (`DEMO_PASSWORD_*`) a `JWT_SECRET` v `.env`.
- Chce-li kolega aplikaci dlouhodobě a s vlastními analýzami, ať si ji spustí sám podle návodu výše (s vlastním klíčem).

## Zpětná vazba lékaře

Lékař potvrzuje, mění stupeň, zamítá komplikace a může odebrat citaci AI jako nerelevantní (`×` u citace). Vše se ukládá jako review akce + FHIR `Provenance`; odebraná citace platí i pro novou analýzu. Export pro ladění promptu a pravidel: `make feedback-export`. Podrobně `documentation/zpetna_vazba.md`.

## Import XML

Lékař nebo admin: menu uživatele → **Importovat XML** (nebo `POST /api/v1/imports`). Originál se uloží beze změny do `data/imports/`, převede parserem do FHIR, uloží a na pozadí se spustí analýza. Název souboru musí začínat pseudonymem (`SYN-0001_…xml`).

## Evaluace (spouští člověk s klíčem)

Podrobný plán a návod: **`documentation/testovani.md`**. Ladí se na dev sadě (`eval/dev_cases.txt`, 50 případů z trainu), test (151) jen jednou na konci:

```bash
make labels-stats     # rozložení tříd v train/test
make eval-dev-smoke   # 10 dev případů, rychlý režim – ověří běh, čas, tokeny
make baseline-dev     # zero-shot baseline na dev
make eval-dev NAME=v1 # pipeline na dev → runs/<datum>_dev_v1/report.md + errors.csv
make index-train      # volitelně few-shot index z train splitu (stáhne embedding model e5)
make baseline FINAL=1 # finální měření na testu (bez FINAL=1 skončí chybou)
make eval FINAL=1
make ablation FINAL=1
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
