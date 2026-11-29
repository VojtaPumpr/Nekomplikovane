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

1. rsync repa (bez `.env`, `out-demo/`, `runs/`) a zvlášť `runs/export/analyzy.json`,
2. `.env` na serveru: `STORAGE_BACKEND=iris`, `COMPOSE_PROFILES=iris`, porty IRIS/backendu/frontendu jen
   na `127.0.0.1`; vygeneruje `IRIS_PASSWORD` a `JWT_SECRET`, když jsou výchozí; klíč LLM a jiné
   hodnoty nemění; FEWSHOT rozhodne podle RAM (`fewshot-env.sh`),
3. IRIS (služba `iris`, kontejner `iris-fhir`, volume `mezi-radky_iris-data`), FHIR server, vlastní heslo,
4. demo data `dataset_demo/` → `out-demo/` (jen při změně) → IRIS (jen když tam je méně pacientů),
5. import analýz (už naimportované přeskočí), backend + frontend, DuckDNS + nginx + certbot.

Všechno Python běží v kontejneru backendu, na serveru není potřeba Python ani make.

Klíč pro nové analýzy (Claude) jen v `~/mezi-radky/.env` na serveru – `documentation/analyzy_demo.md`, kap. 5.
Po úpravě `.env`: `docker compose up -d` v `~/mezi-radky` (porty zůstávají na 127.0.0.1, jsou v `.env`).

**Nikdy:** `docker compose down -v`, `make reset-iris`, `make renew_all` (smažou data IRIS).

## Původní nasazení bez IRIS: `make deploy-vps`

Demo data v paměti (7 pacientů). Po přechodu na IRIS už nepoužívat.
