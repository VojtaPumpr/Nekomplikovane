# Nasazení na VPS (mezi-radky.duckdns.org)

## Aplikace nad IRIS (produkce): `make deploy-vps-iris`

Spouští se **z vlastního počítače** v kořeni repa (po `git pull`), ne na serveru:

```
make deploy-vps-iris      # nasazení (opakovatelné, nic nemaže)
make vps-iris-status      # pacienti v IRIS, naimportované analýzy, backend, porty IRIS
```

Předpoklady: SSH host `vps` v `~/.ssh/config`, na VPS Docker s `docker compose`, curl, nginx,
certbot, sudo. Doporučeno ≥ 8 GB RAM (IRIS 2–4 GB + few-shot model), ≥ 10 GB volného disku.

Co udělá (`packaging/vps/deploy-iris.sh` na serveru):

1. rsync repa (bez `.env`, `out-demo/`, `runs/`, `.deploy-state/`) a zvlášť `runs/export/analyzy.json`,
2. `.env` na serveru: `STORAGE_BACKEND=iris`, `COMPOSE_PROFILES=iris`, `IRIS_COMPOSE`, porty
   IRIS/backendu/frontendu jen na `127.0.0.1`; vygeneruje `IRIS_PASSWORD` a `JWT_SECRET`, když jsou
   výchozí; klíč LLM a jiné hodnoty nemění; FEWSHOT rozhodne podle RAM (`fewshot-env.sh`),
3. IRIS (služba `iris`, kontejner `iris-fhir`, volume `iris-fhir_iris-data` sdílený i s `make docker-up`),
   FHIR server (`/opt/setup_fhir.py`), vlastní heslo nastavené přes IRIS session,
4. demo data `dataset_demo/` → `out-demo/` (jen při změně vstupů) → IRIS (jen když tam je méně pacientů),
5. import analýz (už naimportované přeskočí; při nových restartuje backend), backend + frontend,
   DuckDNS + nginx + certbot (`deploy.sh --web-only`, tail je v `deploy-common.sh`).

Všechno Python běží v kontejneru backendu, na serveru není potřeba Python ani make.
Few-shot index se plní na pozadí při startu backendu (`ensure_fewshot_index.py`, `FEWSHOT=1`);
kontrola `make few-shot-check`.

Klíč pro nové analýzy (Claude) jen v `~/mezi-radky/.env` na serveru – `documentation/analyzy_demo.md`, kap. 5.
Po úpravě `.env`: `docker compose up -d` v `~/mezi-radky` (porty zůstávají na 127.0.0.1, jsou v `.env`).

**Nikdy:** `docker compose down -v`, `make reset-iris`, `make renew_all`, `make load-demo FORCE=1`
(smažou/přepíšou data IRIS). Detailní příkazy níže.

## Ruční import analýz později

Deploy je importuje sám (`runs/export/analyzy.json` posílá `make deploy-vps-iris`). Ručně:

```
make export-analyses                                   # → runs/export/analyzy.json
make deploy-vps-iris                                   # pošle soubor a naimportuje (idempotentní)
# nebo bez redeploye:
scp runs/export/analyzy.json vps:mezi-radky/runs/export/analyzy.json
ssh vps 'cd mezi-radky && make import-analyses DRY=1'  # kontrola otisků citací
ssh vps 'cd mezi-radky && make import-analyses'        # import + automatický restart backendu
```

## Zálohy

Data jsou ve volume `iris-fhir_iris-data` (IRIS durable SYS) a `app-data` (HF cache modelu):

```bash
ssh vps 'cd mezi-radky && docker compose stop iris &&
         docker run --rm -v iris-fhir_iris-data:/d -v $HOME:/b alpine tar czf /b/iris-data-$(date +%F).tgz -C /d . &&
         docker compose start iris'
```

## Změna hesla IRIS

Heslo generuje a nastavuje deploy (`IRIS_PASSWORD` v `.env`, marker `.deploy-state/iris-password`).
Změna = upravit `IRIS_PASSWORD` v `~/mezi-radky/.env` a znovu spustit `make deploy-vps-iris`
(aplikuje se na SuperUser, _SYSTEM, Admin). Ručně:

```bash
docker exec -i iris-fhir iris session IRIS -U %SYS <<'EOF'
set p("Password")="NOVE_HESLO"
for u="SuperUser","_SYSTEM","Admin" { if ##class(Security.Users).Exists(u) { set sc=##class(Security.Users).Modify(u,.p) write u," ",$system.Status.IsOK(sc),! } }
halt
EOF
```

## Troubleshooting

| Problém | Kam kouknout |
|---|---|
| IRIS nestartuje | `docker logs iris-fhir`; `make deploy-vps-iris` znovu (idempotentní) |
| FHIR 401 | `IRIS_USER`/`IRIS_PASSWORD` v `.env` ≠ heslo v IRIS (deploy je umí znovu nastavit) |
| Backend „connection refused“ na iris | `docker compose ps` – kontejner `iris-fhir` musí běžet |
| Few-shot nefunguje | `grep FEWSHOT .env` (má být 1), `make few-shot-check`, `docker compose logs backend \| grep few-shot` |
| IRIS vidět z internetu | `make vps-iris-status` kontroluje porty; `IRIS_BIND=127.0.0.1:` v `.env` |
| Importované analýzy nejsou vidět | deploy/`import-analyses` restartují backend; jinak `make app-reload` |
| 504 u statistik | nginx `proxy_read_timeout` (300 s v `nginx-mezi-radky.conf` i `frontend/nginx.conf`) |

## Původní nasazení bez IRIS: `make deploy-vps`

Demo data v paměti (7 pacientů). Po přechodu na IRIS už nepoužívat.
