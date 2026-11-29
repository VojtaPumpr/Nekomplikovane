#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
TIMEOUT_SECONDS=500
FHIR_READY_TIMEOUT=300
FHIR_URL="http://localhost:52773/fhir/r4"
# Root .env: tento compose projekt má project-dir docker/iris-fhir a root .env
# sám nečte – IRIS_BIND=127.0.0.1: by jinak na serveru nefungoval.
if [ -f "$ROOT_DIR/.env" ]; then
  set -a; . "$ROOT_DIR/.env"; set +a
fi

FHIR_USER="${IRIS_USER:-SuperUser}"
FHIR_PASSWORD="${IRIS_PASSWORD:-SYS}"

mkdir -p "$ROOT_DIR/out/fhir"

docker compose -f "$SCRIPT_DIR/docker-compose.yml" up --build -d

start=$SECONDS
until docker exec iris-fhir iris session IRIS -U %SYS 'write "ready",!' >/dev/null 2>&1; do
  if [ "$(docker inspect -f '{{.State.Running}}' iris-fhir 2>/dev/null)" != "true" ]; then
    echo "ERROR: container iris-fhir neběží. Zkontroluj: docker logs iris-fhir" >&2
    exit 1
  fi
  if [ $((SECONDS - start)) -ge $TIMEOUT_SECONDS ]; then
    echo "ERROR: IRIS není připravený po ${TIMEOUT_SECONDS}s. Zkontroluj: docker logs iris-fhir" >&2
    exit 1
  fi
  echo "Čekám na IRIS... ($((SECONDS - start))s)"
  sleep 2
done

fhir_ready() {
  local code
  code="$(curl -s -o /dev/null -w '%{http_code}' -m 5 -u "$FHIR_USER:$FHIR_PASSWORD" "$FHIR_URL/metadata" || true)"
  [ "$code" = "200" ]
}

setup_fhir() {
  # /opt kopie je v image (Dockerfile) – bind-mount ./docker/iris-fhir ji nepřekrývá
  # a na "Permission denied" nesahá. Starší image bez /opt: skript streamem do /tmp.
  if docker exec iris-fhir test -r /opt/setup_fhir.py; then
    docker exec iris-fhir irispython /opt/setup_fhir.py
  else
    docker exec -i iris-fhir sh -c 'cat > /tmp/setup_fhir.py' < "$SCRIPT_DIR/setup_fhir.py"
    docker exec iris-fhir irispython /tmp/setup_fhir.py
  fi
}

# Instalace FHIR serveru může skončit nenulovým kódem, i když IRIS na pozadí
# ještě dotahuje import balíčků; rozhoduje až dostupnost /metadata.
if ! setup_fhir; then
  echo "setup_fhir.py neskončil čistě (IRIS může dobíhat instalaci) – zkouším znovu..."
  sleep 5
  setup_fhir || true
fi

start=$SECONDS
until fhir_ready; do
  if [ $((SECONDS - start)) -ge $FHIR_READY_TIMEOUT ]; then
    echo "ERROR: FHIR endpoint neodpovídá po ${FHIR_READY_TIMEOUT}s: $FHIR_URL/metadata" >&2
    echo "Zkontroluj: docker logs iris-fhir" >&2
    exit 1
  fi
  echo "Čekám na FHIR endpoint... ($((SECONDS - start))s)"
  sleep 3
done

echo "IRIS FHIR je připravený na $FHIR_URL"
