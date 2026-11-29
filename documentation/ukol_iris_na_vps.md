# Úkol pro agenta: IRIS + 500 pacientů na VPS (mezi-radky.duckdns.org)

> **Hotovo 2026-11-29:** `make deploy-vps-iris` (`packaging/vps/deploy-iris.sh`, návod `packaging/vps/README.md`).
> Níže původní zadání.

## Cíl

Produkční nasazení na VPS (`https://mezi-radky.duckdns.org`) má běžet **nad databází InterSystems IRIS
s FHIR serverem**, do které je nahraných **všech 500 případů** z `dataset/synthetic/`. Dnes tam běží
aplikace nad in-memory úložištěm (demo data). Výsledek musí jít zopakovat jedním příkazem
(`make deploy-vps-iris`) a musí být popsaný v `packaging/vps/README.md`.

Hotovo je, když:

1. na VPS běží kontejner `iris-fhir` a `GET http://127.0.0.1:52773/fhir/r4/metadata` (z VPS) vrací 200,
2. `GET .../Patient?_summary=count` vrací `"total": 500`,
3. backend na VPS běží se `STORAGE_BACKEND=iris` a `https://mezi-radky.duckdns.org` po přihlášení
   `lekar` ukazuje 500 pacientů, po přihlášení `vedeni` stránku Statistiky s 500 případy
   (`Nemocnice celkem` = 500 nebo méně jen o vyřazené dle KZP),
4. porty IRIS (52773, 1972) **nejsou dostupné z internetu**,
5. opakované spuštění `make deploy-vps-iris` nesmaže data ani nenahrává pacienty znovu, když už tam jsou.

Před prací si přečti `documentation/AGENTS.md` (pravidla projektu – hlavně: klinická data se nemažou,
žádné tajné klíče do repa, dataset se nemění) a zapiš rozhodnutí do `documentation/DECISIONS.md`,
problémy do `documentation/PROGRESS.md`.

## Současný stav (ověřeno v kódu, větev `main`)

| Co | Kde | Poznámka |
|---|---|---|
| Nasazení aplikace | `packaging/vps/Makefile` → `make deploy-vps` | `rsync` repa na `vps:~/mezi-radky` (SSH host `vps` z `~/.ssh/config`), pak `packaging/vps/deploy.sh` na VPS |
| `deploy.sh` | `packaging/vps/deploy.sh` | `docker compose up -d --build` **jen s `docker-compose.yml`** (bez IRIS), porty `127.0.0.1:8000` (backend) a `127.0.0.1:8081` (frontend); DuckDNS; nginx vhost; certbot |
| rsync vynechává | `.env`, `out/`, `data/`, `.git`, `node_modules`, … | `.env` se od 2026-11-28 **nekopíruje** (`--exclude .env`); `deploy.sh` ho při prvním běhu založí z `.env.example`, jinak se spravuje jen na VPS |
| Úložiště backendu | `docker-compose.yml`: `STORAGE_BACKEND: ${STORAGE_BACKEND:-memory}` | bez úpravy `.env` na VPS běží `memory` |
| IRIS | `docker/iris-fhir/` (`start.sh`, `docker-compose.yml`, `setup_fhir.py`, `Dockerfile`) | `make docker-up` = `docker/iris-fhir/start.sh`; kontejner `iris-fhir`, volume `iris-fhir_iris-data`; **porty `1972` a `52773` publikované na 0.0.0.0** |
| Aplikace nad IRIS | `docker-compose.iris.yml` → `make up-iris` | backend se k IRIS připojuje přes `host.docker.internal` (extra_hosts `host-gateway`) na publikované porty |
| XML → FHIR | `make build` (`python3 -m xml_parser build --dataset dataset --out out`) | parser nemá závislosti (`pyproject.toml: dependencies = []`), stačí `python3` + `PYTHONPATH` (Makefile ho exportuje); výstup `out/fhir/` |
| Nahrání do IRIS | `make load` (`python3 -m xml_parser load --input out/fhir --base-url http://localhost:52773/fhir/r4 --workers 8`) | uživatel/heslo FHIR: přepínače `--user`/`--password`, výchozí `SuperUser`/`SYS`; `make load FORCE=1` přenačte existující |
| Demo účty | backend při startu volá `scripts/seed_if_empty.py` – nad IRIS založí jen účty (`lekar`, `lekar2`, `sestra`, `pacient`, `admin`, `vedeni`) když app store je prázdný; ručně `make seed-doctor` | hesla z `DEMO_PASSWORD_*`, výchozí `demo` |

## Známé problémy, které musíš vyřešit

1. **`setup_fhir.py`: Permission denied.** `docker/iris-fhir/docker-compose.yml` bind-mountuje
   `docker/iris-fhir` do `/home/irisowner/dev`; když soubory na hostiteli nejsou čitelné pro uid
   kontejneru (`irisowner`), `start.sh` selže na `irispython /home/irisowner/dev/setup_fhir.py`
   (u vývojáře lokálně se stalo i po `chmod -R a+rX`). Funkční obejití:
   ```
   cat docker/iris-fhir/setup_fhir.py | docker exec -i iris-fhir sh -c 'cat > /tmp/setup_fhir.py'
   docker exec iris-fhir irispython /tmp/setup_fhir.py
   ```
   Lepší oprava: `setup_fhir.py` je už v image (`COPY . .` v `Dockerfile`), bind-mount ho jen
   překrývá. Spouštěj ho z cesty, kterou mount nepřekrývá (např. v Dockerfile ho zkopíruj i do
   `/opt/setup_fhir.py` a `start.sh` volej tu), nebo bind-mount pro VPS vynech. Lokální vývoj nesmí
   přestat fungovat.
2. **IRIS porty veřejně.** Docker publikuje `1972:1972` a `52773:52773` na všechna rozhraní a obchází
   tím i `ufw`. Na VPS je naváž na `127.0.0.1` (override compose souboru nebo proměnné jako
   u `BACKEND_BIND`). **Pozor:** backend z `docker-compose.iris.yml` jde na IRIS přes
   `host.docker.internal` (= IP docker bridge, ne loopback), takže po navázání na `127.0.0.1` ho
   nedosáhne. Řešení vyber a zdůvodni v DECISIONS, např.:
   - backend a IRIS na společné docker síti (backend `IRIS_HOST=iris-fhir`,
     `IRIS_FHIR_URL=http://iris-fhir:52773/fhir/r4`), porty IRIS publikované jen na `127.0.0.1`
     (kvůli `make load` z hostitele), nebo
   - publikovat IRIS na IP docker bridge (`172.17.0.1`) a firewall.
   Ověř zvenku (z jiného stroje), že `52773` a `1972` nejsou dosažitelné.
3. **Hesla.** IRIS má `SuperUser`/`SYS` (Dockerfile), demo účty `demo`. Na veřejném serveru:
   změň heslo IRIS (a předávej ho backendu přes `IRIS_PASSWORD` a `make load` přes `--password`)
   a nastav `DEMO_PASSWORD_*` v `.env` **na VPS**. Hesla nepiš do repa (pravidlo 4 v AGENTS.md) –
   jen do `.env` na serveru; `.env.example` doplň o proměnné bez hodnot.
4. **`.env` z rsync – hotovo.** `make deploy-vps` už `.env` nekopíruje (lokální `.env` může obsahovat
   osobní LLM klíč vývojáře, který na server nesmí). Pro IRIS deploy to zachovej; `deploy-iris.sh`
   při chybějícím `.env` založí ho z `.env.example` se `STORAGE_BACKEND=iris`.
5. **Paměť a disk.** IRIS for Health potřebuje cca 2–4 GB RAM a pár GB disku; 500 případů FHIR je
   malé. Ověř `free -h` a `df -h` na VPS; když nestačí, zastav a napiš to do PROGRESS.
6. **Port 8080 je na VPS obsazený jiným projektem** (komentář v `deploy.sh`) – zachovej
   `127.0.0.1:8000` a `127.0.0.1:8081`.

## Co implementovat

1. `packaging/vps/deploy-iris.sh` (běží na VPS, idempotentní):
   1. založ `.env`, pokud chybí (z `.env.example`, `STORAGE_BACKEND=iris`); existující nepřepisuj,
   2. spusť IRIS (oprava z bodu 1, porty dle bodu 2) a počkej na `/fhir/r4/metadata` = 200,
   3. **data:** na VPS se nahrává demo dataset se smyšlenými identitami (`documentation/demo_dataset.md`):
      `make build-demo` a `make load-demo` místo `make build`/`make load` (lékaři se nahrávají první).
      `make build-demo` jen když `out-demo/fhir/index.json` chybí nebo se změnil `dataset_demo/`
      (využij `scripts/renew_check.py fingerprint build` jako `build-split` v Makefile),
   4. `make load-demo` jen když `Patient?_summary=count` < 500 (nikdy `reset-iris`, nikdy `down -v`),
   5. aplikace nad IRIS: `docker compose -f docker-compose.yml -f docker-compose.iris.yml
      [-f packaging/vps/docker-compose.vps.yml] up -d --build` s `BACKEND_BIND=127.0.0.1:`,
      `BACKEND_PORT=8000`, `FRONTEND_BIND=127.0.0.1:`, `FRONTEND_PORT=8081`,
   6. účty: spolehni se na `seed_if_empty.py`; když app store v IRIS už účty má, ale chybí `vedeni`,
      spusť `seed_demo.py --users-only --only-user vedeni` v backend kontejneru,
   7. nginx/DuckDNS/certbot – znovu použij části z `deploy.sh` (nekopíruj, vytáhni do funkce
      nebo zavolej `deploy.sh` s přepínačem).
2. `packaging/vps/Makefile`: cíl `deploy-vps-iris` (rsync s `--exclude .env`, pak
   `ssh vps 'cd mezi-radky && ./packaging/vps/deploy-iris.sh'`), případně `vps-iris-status`
   (počet pacientů, health backendu).
3. `packaging/vps/README.md`: předpoklady (SSH host `vps`, Docker, nginx, certbot, python3 na VPS),
   první nasazení, aktualizace, ověření (příkazy z „Hotovo je, když“), co se nikdy nesmí spustit
   (`make reset-iris`, `make renew_all`, `docker compose down -v`), zálohy volume `iris-fhir_iris-data`.
4. Původní `make deploy-vps` (memory) nech funkční.

## Ověření (proveď a výsledky zapiš do PROGRESS)

```
make deploy-vps-iris
ssh vps 'curl -s -o /dev/null -w "%{http_code}\n" -u SuperUser:<heslo> http://127.0.0.1:52773/fhir/r4/metadata'   # 200
ssh vps 'curl -s -u SuperUser:<heslo> "http://127.0.0.1:52773/fhir/r4/Patient?_summary=count"'                    # "total":500
ssh vps 'curl -s http://127.0.0.1:8000/api/health'
curl -sm 5 http://mezi-radky.duckdns.org:52773/ ; echo "exit=$?"     # z jiného stroje: musí selhat (timeout/refused)
make deploy-vps-iris   # podruhé: nesmí nahrávat znovu ani nic mazat
```
V prohlížeči: `https://mezi-radky.duckdns.org` → `lekar` vidí 500 pacientů; `vedeni` → Statistiky
(první výpočet nad 500 pacienty může trvat desítky sekund – pokud nginx vrátí 504, zvyš
`proxy_read_timeout` ve vhostu a zapiš do DECISIONS).

## Co nedělat

- nemazat volume IRIS ani data (`reset-iris`, `renew_all`, `down -v`),
- neměnit `dataset/`, negenerovat vlastní pacienty,
- necommitovat hesla ani serverový `.env`,
- nevystavovat IRIS do internetu ani dočasně,
- nespouštět LLM analýzy na serveru, dokud v `.env` není klíč (`documentation/analyzy_demo.md`, kap. 5; blok Clavien–Dindo ve statistikách
  bude ukazovat „Bez analýzy“ – to je očekávané).

## Navazující krok: hotové analýzy

Analýzy vybraných demo pacientů se počítají lokálně s klíčem vývojáře a na server se přenesou jako
soubor (`documentation/analyzy_demo.md`). Po nasazení IRIS stačí soubor nahrát a naimportovat –
klíč na to není potřeba. Few-shot (IRIS Vector Search) pro nové analýzy na serveru je automatický:
`deploy-iris.sh` musí před `docker compose up --build` zavolat `./packaging/vps/fewshot-env.sh`
(jako `deploy.sh`) a backend při startu index naplní sám (`documentation/analyzy_demo.md`, kap. 4).
Import ověří, že na serveru je stejná verze `out-demo` (otisk textu
citovaných dokumentů), takže `make build-demo` na VPS musí vzniknout ze stejného `dataset_demo/`.
