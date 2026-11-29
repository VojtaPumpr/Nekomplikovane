#!/usr/bin/env bash
# Běží NA VPS (voláno z `make deploy-vps-iris` po rsync). Idempotentní redeploy:
# IRIS (FHIR server + demo data) jen podle potřeby + backend/frontend nad IRIS
# + DuckDNS/nginx/certbot. NIKDY nemaže data – žádný `make reset-iris` ani
# `docker compose down -v` (viz packaging/vps/README.md).
set -euo pipefail

cd "$HOME/mezi-radky"
COMPOSE="docker compose --profile iris"   # služba iris v docker-compose.yml (kontejner iris-fhir)
FHIR_URL="http://127.0.0.1:52773/fhir/r4" # IRIS porty jsou na loopbacku (IRIS_BIND níže)

mem_gb=$(free -g | awk '/^Mem:/{print $2}')
disk_gb=$(df -BG --output=avail "$HOME" | tail -1 | tr -dc '0-9')
echo "== Prostředky: RAM ${mem_gb:-?} GB, volný disk ${disk_gb:-?} GB =="
[ "${disk_gb:-99}" -ge 5 ] || { echo "Málo místa na disku (<5 GB)" >&2; exit 1; }
[ "${mem_gb:-99}" -ge 4 ] || echo "POZOR: RAM < 4 GB – IRIS + model e5 může být pomalý."

# --- .env: serverový soubor (rsync ho nikdy nepřepíše). Vznikne se STORAGE_BACKEND=iris;
# existující hodnoty se nemění, jen se doplní klíče, které IRIS layout vyžaduje.
if [ ! -f .env ]; then
  sed 's/^STORAGE_BACKEND=.*/STORAGE_BACKEND=iris/' .env.example > .env
  chmod 600 .env
  echo "== .env založen se STORAGE_BACKEND=iris – doplň hesla/klíč: nano ~/mezi-radky/.env"
elif ! grep -q '^STORAGE_BACKEND=iris' .env; then
  if grep -q '^STORAGE_BACKEND=' .env; then
    sed -i 's/^STORAGE_BACKEND=.*/STORAGE_BACKEND=iris/' .env
  else
    echo 'STORAGE_BACKEND=iris' >> .env
  fi
  echo "== .env: STORAGE_BACKEND přepnut na iris"
fi
# IRIS porty jen na loopback – jinak je databáze s default heslem vidět z internetu.
grep -q '^IRIS_BIND=' .env || echo 'IRIS_BIND=127.0.0.1:' >> .env
# Host-side make cíle (import-analyses, index-train-docker, app-reload, up-iris)
# musejí používat compose layout s profilem iris – jinak backend nenajde.
grep -q '^IRIS_COMPOSE=' .env || echo 'IRIS_COMPOSE=--profile iris' >> .env

set -a; . ./.env; set +a
IRIS_USER="${IRIS_USER:-SuperUser}"
IRIS_PASSWORD="${IRIS_PASSWORD:-SYS}"

echo "== IRIS (kontejner iris-fhir) =="
$COMPOSE up -d --build iris

start=$SECONDS
until docker exec iris-fhir iris session IRIS -U %SYS 'write "ready",!' >/dev/null 2>&1; do
  if [ "$(docker inspect -f '{{.State.Running}}' iris-fhir 2>/dev/null)" != "true" ]; then
    echo "ERROR: kontejner iris-fhir neběží. Zkontroluj: docker logs iris-fhir" >&2
    exit 1
  fi
  if [ $((SECONDS - start)) -ge 500 ]; then
    echo "ERROR: IRIS není připravený po 500 s. Zkontroluj: docker logs iris-fhir" >&2
    exit 1
  fi
  echo "Čekám na IRIS... ($((SECONDS - start))s)"
  sleep 2
done

# FHIR server (idempotentní; /opt kopie z image – bind-mount na VPS nemusí být čitelný).
setup_fhir() {
  if docker exec iris-fhir test -f /opt/setup_fhir.py; then
    docker exec iris-fhir irispython /opt/setup_fhir.py
  else
    docker exec -i iris-fhir sh -c 'cat > /tmp/setup_fhir.py' < docker/iris-fhir/setup_fhir.py
    docker exec iris-fhir irispython /tmp/setup_fhir.py
  fi
}
# Instalace může skončit nenulově, i když IRIS na pozadí ještě dotahuje import;
# rozhoduje až dostupnost /metadata.
if ! setup_fhir; then
  echo "setup_fhir.py neskončil čistě – zkouším znovu..."
  sleep 5
  setup_fhir || true
fi

start=$SECONDS
until [ "$(curl -s -o /dev/null -w '%{http_code}' -m 5 -u "$IRIS_USER:$IRIS_PASSWORD" "$FHIR_URL/metadata" || true)" = "200" ]; do
  if [ $((SECONDS - start)) -ge 300 ]; then
    echo "ERROR: FHIR endpoint neodpovídá po 300 s: $FHIR_URL/metadata" >&2
    echo "Zkontroluj: docker logs iris-fhir" >&2
    exit 1
  fi
  echo "Čekám na FHIR endpoint... ($((SECONDS - start))s)"
  sleep 3
done

# --- demo data: build jen při změně vstupů (fingerprint), load jen když < 500 pacientů
fp() { find dataset_demo src/xml_parser scripts/enrich_demo_fhir.py -type f -print0 2>/dev/null | sort -z | xargs -0 -r sha256sum | sha256sum | cut -d' ' -f1; }
if [ ! -f out-demo/fhir/index.json ] || [ "$(fp)" != "$(cat out-demo/.build-fp 2>/dev/null || true)" ]; then
  echo "== build-demo (dataset_demo → out-demo/fhir) =="
  make build-demo
  fp > out-demo/.build-fp
else
  echo "== build-demo: beze změny =="
fi

count=$(curl -s -u "$IRIS_USER:$IRIS_PASSWORD" "$FHIR_URL/Patient?_summary=count" | grep -o '"total": *[0-9]*' | grep -o '[0-9]*' || true)
if [ "${count:-0}" -lt 500 ]; then
  echo "== load-demo (pacientů v IRIS: ${count:-0} < 500) =="
  make load-demo
else
  echo "== IRIS má ${count} pacientů – load přeskakuji =="
fi

./packaging/vps/fewshot-env.sh   # zapíše FEWSHOT do .env (jen jednou); compose ho přebere při buildu backendu

echo "== Aplikace nad IRIS (backend+frontend) =="
# Host 8080 is already taken by another project on this VPS, 8000/8081 are free.
# Bound to 127.0.0.1 only; traffic goes through the host nginx.
BACKEND_BIND=127.0.0.1: BACKEND_PORT=8000 \
FRONTEND_BIND=127.0.0.1: FRONTEND_PORT=8081 \
  $COMPOSE up -d --build backend frontend

# demo účty (seed_if_empty pokrývá čistý store; tohle doplní lekar/vedeni do existujícího)
$COMPOSE run --rm --no-deps -T backend \
  python /app/scripts/seed_demo.py --users-only --only-user lekar --only-user vedeni || true

. ./packaging/vps/deploy-common.sh
setup_edge

echo
echo "Hotovo: https://mezi-radky.duckdns.org  (storage: iris, FHIR v iris-fhir na 127.0.0.1:52773)"
echo "Few-shot index se plní na pozadí při startu backendu (FEWSHOT=1); kontrola: make few-shot-check"
