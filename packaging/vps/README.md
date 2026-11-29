# Nasazení na VPS s IRIS

Aplikace nad InterSystems IRIS (FHIR + Vector Search pro few-shot) na serveru
`vps` (SSH alias v `~/.ssh/config`), adresář `~/mezi-radky`, doména
`mezi-radky.duckdns.org` přes host nginx + Let's Encrypt.

Zadání: `documentation/ukol_iris_na_vps.md`. Rozhodnutí: `documentation/DECISIONS.md`
(sekce „Nasazení na VPS s IRIS“).

## Předpoklady

Na VPS: Docker (compose v2), `make`, `python3` (jen stdlib – `build-demo`/`load-demo`),
nginx, certbot, `curl`. SSH host `vps` v `~/.ssh/config`. Lokálně: `rsync`, `ssh`.

## První nasazení

```bash
make deploy-vps-iris        # rsync + IRIS + demo data + aplikace (idempotentní)
```

Skript `packaging/vps/deploy-iris.sh` na serveru:

1. založí `.env` z `.env.example` se `STORAGE_BACKEND=iris` (existující `.env`
   jen doplní o `IRIS_BIND=127.0.0.1:` a `IRIS_COMPOSE=--profile iris`),
2. nastartuje `iris` službu (kontejner `iris-fhir`, porty 1972/52773 jen na
   `127.0.0.1`), počká na IRIS a nainstaluje FHIR server (`/opt/setup_fhir.py`),
3. `make build-demo` jen při změně vstupů (fingerprint `out-demo/.build-fp`),
   `make load-demo` jen když `Patient?_summary=count` < 500,
4. `fewshot-env.sh` zapíše `FEWSHOT=1` (IRIS + ≥ 8 GB RAM) a sestaví
   backend+frontend; few-shot index se naplní na pozadí při startu backendu,
5. DuckDNS + nginx vhost + certbot (sdílené s `deploy.sh` přes `deploy-common.sh`).

Po prvním deployi doplň na serveru `~/mezi-radky/.env` (`nano`):

```bash
JWT_SECRET=<dlouhý náhodný řetězec ≥32 znaků>
DEMO_PASSWORD_DOCTOR=...   # a ostatní DEMO_PASSWORD_*
IRIS_PASSWORD=...          # viz „Změna hesla IRIS“ níže
LLM_API_KEY=...            # jen pokud mají na serveru běžet NOVÉ analýzy
```

a přebuduj: `ssh vps 'cd mezi-radky && docker compose --profile iris up -d --build backend'`

## Ověření

```bash
make vps-iris-status        # "total":500 + {"status":"ok","storage":"iris"}
ssh vps 'cd mezi-radky && make few-shot-check'   # few-shot index (po naplnění)
curl -m 5 http://<IP-VPS>:52773/fhir/r4/metadata # zvenčí MUSÍ selhat (loopback)
```

Few-shot index se plní na pozadí při startu backendu (trvá desítky minut, ~349
případů train splitu). Do té doby analýzy běží bez few-shot. Ručně:
`ssh vps 'cd mezi-radky && make index-train-docker'`.

## 50 zanalyzovaných pacientů z lokálního stroje

```bash
make export-analyses                          # → runs/export/analyzy.json
ssh vps 'mkdir -p mezi-radky/runs/export'
scp runs/export/analyzy.json vps:mezi-radky/runs/export/analyzy.json
ssh vps 'cd mezi-radky && make import-analyses DRY=1'   # kontrola otisků citací
ssh vps 'cd mezi-radky && make import-analyses'         # import + restart backendu
```

Import ověří SHA-256 otisky citovaných dokumentů proti serverovému FHIR – musí
odpovídat stejnému `out-demo` buildu (jinak by citace ukazovaly vedle).

## Nové analýzy na serveru

V `.env` na serveru: `LLM_API_KEY` (+ případně `LLM_BASE_URL`/`LLM_MODEL`) a
`FEWSHOT=1`. Analýza se spouští z aplikace (UI) nebo přes API – běží na pozadí
v jobů backendu, few-shot bere podobné případy z IRIS indexu.

## Aktualizace aplikace

```bash
make deploy-vps-iris        # znovu: jen rsync + přebild + co chybí; data zůstávají
```

## Co se na serveru NESMÍ spustit

- `make reset-iris` / `make renew_all` – smažou volume `iris-fhir_iris-data`
  (pacienti, uživatelé, reviews, few-shot index),
- `docker compose down -v` nebo `docker volume rm iris-fhir_iris-data`,
- `make reset-patients` bez přemýšlení (maže klinická data, účty nechává),
- `make load-demo FORCE=1` – přenahraje bundly (duplicitní historie); jen vědomě.

## Zálohy

Data jsou ve volume `iris-fhir_iris-data` (IRIS durable SYS) a `app-data`
(HF cache modelu). Záloha za běhu je nejjistější přes IRIS backup, jednoduše:

```bash
ssh vps 'docker compose --profile iris -f ~/mezi-radky/docker-compose.yml stop iris &&
         docker run --rm -v iris-fhir_iris-data:/d -v $HOME:/b alpine tar czf /b/iris-data-$(date +%F).tgz -C /d . &&
         docker compose --profile iris -f ~/mezi-radky/docker-compose.yml start iris'
```

## Změna hesla IRIS

```bash
ssh vps
docker exec iris-fhir iris session IRIS -U %SYS \
  'set u=##class(Security.Users).%OpenId("SuperUser"), u.PasswordExternal="NOVE_HESLO" write u.%Save(),!'
# pak v ~/mezi-radky/.env: IRIS_PASSWORD=NOVE_HESLO
cd ~/mezi-radky && docker compose --profile iris up -d backend
```

## Troubleshooting

| Problém | Kam kouknout |
|---|---|
| IRIS nestartuje | `docker logs iris-fhir`; `make deploy-vps-iris` znovu (idempotentní) |
| FHIR 401 | `IRIS_USER`/`IRIS_PASSWORD` v `.env` ≠ heslo v IRIS |
| Backend „connection refused“ na iris | `docker compose --profile iris ps` – kontejner `iris-fhir` musí běžet |
| Few-shot nefunguje | `grep FEWSHOT .env` (má být 1), `make few-shot-check`, log backendu |
| Importované analýzy nejsou vidět | `import-analyses` už restartuje backend; jinak `make app-reload` |
| 504 u statistik | nginx `proxy_read_timeout` (už 300 s v `nginx-mezi-radky.conf` i `frontend/nginx.conf`) |

Memory režim bez IRIS: `make deploy-vps` (`deploy.sh`, beze změny).
