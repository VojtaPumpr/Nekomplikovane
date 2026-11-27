#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
TIMEOUT_SECONDS=500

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

docker exec iris-fhir irispython /home/irisowner/dev/setup_fhir.py
echo "IRIS FHIR je připravený na http://localhost:52773/fhir/r4"
