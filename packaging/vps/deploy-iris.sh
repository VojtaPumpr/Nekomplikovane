#!/usr/bin/env bash
# Runs ON the VPS (called from `make deploy-vps-iris` after rsync).
#
# The app over InterSystems IRIS for Health with the 500 demo patients (dataset_demo/, fictional
# identities) and the analyses exported by a developer (runs/export/analyzy.json):
#
#   1. .env: IRIS storage, ports only on 127.0.0.1, generated secrets (never overwrites a chosen value)
#   2. IRIS container (service `iris`, compose profile "iris"), FHIR server, own IRIS password
#   3. demo data: XML -> FHIR (only when dataset_demo/ or the parser changed), upload to IRIS
#      (only when IRIS has fewer patients than the build)
#   4. import of the exported analyses (repeatable: already imported ones are skipped)
#   5. backend + frontend over IRIS (accounts and the few-shot index are created by the backend itself)
#   6. DuckDNS + nginx + certbot (deploy.sh --web-only)
#
# Idempotent: a second run builds/uploads/imports nothing again and never deletes data
# (no `down -v`, no reset). Everything runs in containers, the server needs only Docker + curl.
#
#   ./packaging/vps/deploy-iris.sh            # deploy
#   ./packaging/vps/deploy-iris.sh --status   # state only (patients, analyses, health, ports)
set -euo pipefail

APP_DIR="${APP_DIR:-$HOME/mezi-radky}"
cd "$APP_DIR"

FHIR_LOCAL="http://127.0.0.1:52773/fhir/r4"   # from the server (port bound to 127.0.0.1)
FHIR_DOCKER="http://iris:52773/fhir/r4"       # from containers on the compose network
HEALTH_URL="http://127.0.0.1:8000/api/health"
EXPORT_FILE="runs/export/analyzy.json"
DEMO_OUT="out-demo"
STATE_DIR=".deploy-state"                     # rsync excludes it (Makefile)
IRIS_READY_TIMEOUT="${IRIS_READY_TIMEOUT:-600}"
FHIR_READY_TIMEOUT="${FHIR_READY_TIMEOUT:-600}"
HEALTH_TIMEOUT="${HEALTH_TIMEOUT:-600}"
LOAD_WORKERS="${LOAD_WORKERS:-8}"
EXAMPLE_JWT="change-me-to-a-long-random-string-at-least-32-chars"

export COMPOSE_PROFILES=iris
WARNINGS=()

say()  { printf '\n== %s ==\n' "$*"; }
warn() { echo "POZOR: $*" >&2; WARNINGS+=("$*"); }
die()  { echo "CHYBA: $*" >&2; exit 1; }

# ---------------------------------------------------------------- .env helpers
env_get() { grep -E "^$1=" .env 2>/dev/null | tail -n 1 | cut -d= -f2- || true; }

env_set() {  # env_set KEY VALUE – replaces the line (keeps the file's permissions) or appends it
  local key=$1 val=$2 tmp
  if grep -qE "^$key=" .env; then
    tmp=$(mktemp)
    awk -v k="$key" -v v="$val" 'index($0, k "=") == 1 { if (!done) print k "=" v; done = 1; next } { print }' .env > "$tmp"
    cat "$tmp" > .env
    rm -f "$tmp"
  else
    printf '%s=%s\n' "$key" "$val" >> .env
  fi
}

env_del() {  # env_del KEY
  local tmp
  grep -qE "^$1=" .env || return 0
  tmp=$(mktemp)
  awk -v k="$1" 'index($0, k "=") != 1' .env > "$tmp"
  cat "$tmp" > .env
  rm -f "$tmp"
}

random_secret() { head -c "$1" /dev/urandom | od -An -tx1 | tr -d ' \n'; }

# ---------------------------------------------------------------- IRIS / FHIR helpers
iris_user() { local u; u=$(env_get IRIS_USER); echo "${u:-SuperUser}"; }
iris_pass() { env_get IRIS_PASSWORD; }

http_code() {  # http_code PASSWORD URL
  curl -s -o /dev/null -w '%{http_code}' -m 30 -u "$(iris_user):$1" "$2" 2>/dev/null || true
}

fhir_count() {  # fhir_count RESOURCE -> number (0 when FHIR does not answer)
  local body n
  body=$(curl -s -m 60 -u "$(iris_user):$(iris_pass)" "$FHIR_LOCAL/$1?_summary=count" 2>/dev/null || true)
  n=$(printf '%s' "$body" | grep -o '"total"[[:space:]]*:[[:space:]]*[0-9]*' | grep -o '[0-9]*$' | head -n 1 || true)
  echo "${n:-0}"
}

iris_session() {  # ObjectScript from stdin in %SYS (OS authentication of irisowner, no password needed)
  docker exec -i iris-fhir iris session IRIS -U %SYS
}

backend_run() {  # one-off command in the backend image (same network, same .env as the backend)
  docker compose run --rm --no-deps -T "$@"
}

status() {
  local health="NE" check
  echo "Kontejnery:"
  docker compose ps --format '  {{.Service}}: {{.State}} {{.Status}}' 2>/dev/null || docker compose ps
  echo "Pacienti v IRIS:     $(fhir_count Patient)"
  echo "Lékaři v IRIS:       $(fhir_count Practitioner)"
  if [ -f "$EXPORT_FILE" ]; then
    # dry-run: already imported analyses are reported as "přeskočeno"
    check=$(backend_run backend python /app/scripts/import_analyses.py - --dry-run < "$EXPORT_FILE" 2>&1 | grep -E '^Zkontrolováno' || true)
    echo "Analýzy z exportu:   ${check:-nezjištěno} (přeskočeno = už v aplikaci)"
  fi
  if curl -sf -m 10 "$HEALTH_URL" >/dev/null 2>&1; then health="ano"; fi
  echo "Backend odpovídá:    $health ($HEALTH_URL)"
  echo "Few-shot:            FEWSHOT=$(env_get FEWSHOT)"
  check_ports || true
}

check_ports() {  # IRIS must listen only on 127.0.0.1 (docker publishes around ufw)
  command -v ss >/dev/null 2>&1 || { warn "ss chybí – veřejné porty IRIS neověřeny"; return 0; }
  local open
  open=$(ss -ltnH 2>/dev/null | awk '{print $4}' | grep -E ':(52773|1972)$' | grep -vE '^(127\.0\.0\.1|\[::1\]):' || true)
  if [ -n "$open" ]; then
    warn "IRIS poslouchá i mimo 127.0.0.1: $(echo "$open" | tr '\n' ' ') – zkontroluj IRIS_BIND v .env"
    return 1
  fi
  echo "Porty IRIS:          jen 127.0.0.1 (z internetu nedostupné)"
}

if [ "${1:-}" = "--status" ]; then
  status
  exit 0
fi

# ---------------------------------------------------------------- 0. prerequisites
say "Kontrola serveru"
command -v docker >/dev/null || die "chybí docker"
docker compose version >/dev/null 2>&1 || die "chybí docker compose (plugin v2)"
command -v curl >/dev/null || die "chybí curl"
[ -d dataset_demo ] || die "chybí dataset_demo/ – spusť deploy z kořene repa (make deploy-vps-iris)"
mem_gb=$(free -g 2>/dev/null | awk '/^Mem:/{print $2}' || echo 0)
disk_gb=$(df -Pk . | awk 'NR==2{print int($4/1024/1024)}')
echo "RAM ${mem_gb:-?} GB, volný disk ${disk_gb:-?} GB"
[ "${mem_gb:-0}" -ge 3 ] || warn "RAM ${mem_gb} GB – IRIS potřebuje 2–4 GB, může být pomalý nebo spadnout"
[ "${disk_gb:-0}" -ge 10 ] || warn "volný disk ${disk_gb} GB – image IRIS a backendu potřebují ~10 GB"
mkdir -p "$STATE_DIR"

# ---------------------------------------------------------------- 1. .env
say ".env (IRIS, porty jen na 127.0.0.1, tajné hodnoty)"
if [ ! -f .env ]; then
  cp .env.example .env
  echo ".env založen z .env.example"
fi
chmod 600 .env
env_set STORAGE_BACKEND iris
env_set COMPOSE_PROFILES iris
env_set IRIS_COMPOSE "--profile iris"   # host-side make cíle (import-analyses, app-reload, …)
env_set IRIS_BIND 127.0.0.1:
env_set BACKEND_BIND 127.0.0.1:
env_set BACKEND_PORT 8000
env_set FRONTEND_BIND 127.0.0.1:
env_set FRONTEND_PORT 8081
env_set DATA_DIR /app/data      # the backend's volume (relative ./data from .env.example is not in it)
[ -n "$(env_get IRIS_USER)" ] || env_set IRIS_USER SuperUser

pw=$(iris_pass)
if [ -z "$pw" ] || [ "$pw" = "SYS" ]; then
  env_set IRIS_PASSWORD "$(random_secret 24)"
  echo "IRIS_PASSWORD: vygenerováno nové heslo (je jen v .env na serveru)"
elif ! printf '%s' "$pw" | grep -qE '^[A-Za-z0-9._-]{12,}$'; then
  die "IRIS_PASSWORD v .env musí mít aspoň 12 znaků z A–Z a–z 0–9 . _ - (nebo řádek smaž a skript heslo vygeneruje)"
fi
jwt=$(env_get JWT_SECRET)
if [ -z "$jwt" ] || [ "$jwt" = "$EXAMPLE_JWT" ]; then
  env_set JWT_SECRET "$(random_secret 32)"
  echo "JWT_SECRET: vygenerováno (výchozí hodnota z .env.example by dovolila podvrhnout přihlášení)"
fi
# .env from an older .env.example contained "FEWSHOT=0" – that was a template default, not a
# decision; let fewshot-env.sh decide once by RAM. Later changes of FEWSHOT by hand are kept.
if [ ! -f "$STATE_DIR/fewshot-decided" ]; then
  [ "$(env_get FEWSHOT)" = "0" ] && env_del FEWSHOT
  ./packaging/vps/fewshot-env.sh
  touch "$STATE_DIR/fewshot-decided"
else
  ./packaging/vps/fewshot-env.sh
fi
for k in DEMO_PASSWORD_DOCTOR DEMO_PASSWORD_STAFF DEMO_PASSWORD_PATIENT DEMO_PASSWORD_ADMIN DEMO_PASSWORD_MANAGEMENT; do
  v=$(env_get "$k")
  if [ -z "$v" ] || [ "$v" = "demo" ]; then
    warn "$k je výchozí \"demo\" – na veřejném serveru ho změň v .env (platí pro nově zakládané účty)"
  fi
done

# ---------------------------------------------------------------- 2. IRIS
say "Docker image (IRIS, backend, frontend) – první build trvá dlouho"
docker compose build

say "IRIS"
docker compose up -d iris
start=$SECONDS
iris_ready() { local out; out=$(printf '%s\n' 'write "IRIS-"_"OK",!' 'halt' | iris_session 2>/dev/null || true); [[ $out == *IRIS-OK* ]]; }
until iris_ready; do
  if [ "$(docker inspect -f '{{.State.Running}}' iris-fhir 2>/dev/null)" != "true" ]; then
    docker logs --tail 40 iris-fhir >&2 || true
    die "kontejner iris-fhir neběží (výpis výše)"
  fi
  [ $((SECONDS - start)) -lt "$IRIS_READY_TIMEOUT" ] || die "IRIS není připravený po ${IRIS_READY_TIMEOUT}s (docker logs iris-fhir)"
  echo "čekám na IRIS… $((SECONDS - start))s"
  sleep 5
done
echo "IRIS běží"

# FHIR server (idempotent: an existing endpoint is skipped). /opt copy: the bind-mounted
# /home/irisowner/dev may be unreadable for irisowner (docker/iris-fhir/Dockerfile).
# Older image without the /opt copy: stream the script into /tmp in the container
# (the bind-mounted /home/irisowner/dev file may be unreadable for irisowner).
setup_fhir() {
  if docker exec iris-fhir test -r /opt/setup_fhir.py; then
    docker exec iris-fhir irispython /opt/setup_fhir.py
  else
    docker exec -i iris-fhir sh -c 'cat > /tmp/setup_fhir.py' < docker/iris-fhir/setup_fhir.py
    docker exec iris-fhir irispython /tmp/setup_fhir.py
  fi
}
if ! setup_fhir; then
  echo "setup_fhir.py neskončil čistě (IRIS může dobíhat instalaci) – zkouším znovu za 10 s"
  sleep 10
  setup_fhir || true
fi

# Own password for SuperUser, _SYSTEM and Admin (image default is SYS). Set through an IRIS
# session (OS authentication of irisowner), so it works whatever the old password was. The marker
# holds only a hash – a changed IRIS_PASSWORD in .env is applied on the next run.
pw=$(iris_pass)
pw_hash=$(printf '%s' "$pw" | sha256sum | cut -c1-64)
probe="$FHIR_LOCAL/Patient?_summary=count"
start=$SECONDS
code=$(http_code "$pw" "$probe")
until [ "$code" = "200" ] || [ "$code" = "401" ]; do   # FHIR answers (right or wrong password)
  [ $((SECONDS - start)) -lt "$FHIR_READY_TIMEOUT" ] || die "FHIR ($FHIR_LOCAL) neodpovídá po ${FHIR_READY_TIMEOUT}s (HTTP $code; docker logs iris-fhir)"
  echo "čekám na FHIR… $((SECONDS - start))s (HTTP $code)"
  # 404 = endpoint /fhir/r4 not installed yet (setup_fhir.py failed or IRIS was still busy): install again
  if [ "$code" = "404" ] && [ $(( (SECONDS - start) % 60 )) -lt 5 ]; then setup_fhir || true; fi
  sleep 5
  code=$(http_code "$pw" "$probe")
done
if [ "$code" != "200" ] || [ "$(cat "$STATE_DIR/iris-password" 2>/dev/null || true)" != "$pw_hash" ]; then
  out=$(printf '%s\n' \
    "set p(\"Password\")=\"$pw\"" \
    'for u="SuperUser","_SYSTEM","Admin" { if ##class(Security.Users).Exists(u) { set sc=##class(Security.Users).Modify(u,.p) write "PWD ",u," ",$system.Status.IsOK(sc),! } }' \
    'halt' | iris_session 2>&1 || true)
  if [[ $out != *"PWD SuperUser 1"* ]]; then
    printf '%s\n' "$out" | grep -v "Password" >&2 || true
    die "nepodařilo se nastavit heslo IRIS (výpis výše, řádek s heslem vynechán)"
  fi
  echo "$pw_hash" > "$STATE_DIR/iris-password"
  echo "heslo IRIS nastaveno (SuperUser, _SYSTEM, Admin)"
  start=$SECONDS
  until [ "$(http_code "$pw" "$probe")" = "200" ]; do
    [ $((SECONDS - start)) -lt 120 ] || die "FHIR nepřijímá nové heslo z .env"
    sleep 3
  done
else
  echo "heslo IRIS: beze změny"
fi
wrong=$(http_code "nespravne-$(random_secret 4)" "$probe")
[ "$wrong" = "401" ] || warn "FHIR na špatné heslo vrací HTTP $wrong místo 401"
echo "FHIR server připravený: $FHIR_LOCAL (z internetu nedostupný)"

# ---------------------------------------------------------------- 3. demo data
say "Demo data (dataset_demo/ → FHIR)"
build_fp=$( { (cd dataset_demo && find . -type f -print0 | sort -z | xargs -0 sha256sum)
              find src/xml_parser scripts/enrich_demo_fhir.py -name '*.py' -type f -print0 | sort -z | xargs -0 sha256sum; } \
            | sha256sum | cut -c1-64 )
if [ -f "$DEMO_OUT/fhir/index.json" ] && [ "$(cat "$STATE_DIR/demo-build" 2>/dev/null || true)" = "$build_fp" ]; then
  echo "build: beze změny"
else
  mkdir -p "$DEMO_OUT"
  # Runs as the server user: reads dataset_demo/ whatever its permissions, out-demo/ stays theirs.
  backend_run --user "$(id -u):$(id -g)" \
    -v "$APP_DIR/dataset_demo:/app/dataset_demo:ro" -v "$APP_DIR/$DEMO_OUT:/app/out-demo" \
    backend sh -c 'python -m xml_parser build --dataset /app/dataset_demo --out /app/out-demo \
      && python /app/scripts/enrich_demo_fhir.py --fhir /app/out-demo/fhir --identities /app/dataset_demo/identities.csv'
  [ -f "$DEMO_OUT/fhir/index.json" ] || die "build demo dat nevytvořil $DEMO_OUT/fhir/index.json"
  echo "$build_fp" > "$STATE_DIR/demo-build"
fi
expected=$(find "$DEMO_OUT/fhir" -maxdepth 1 -name '*.json' ! -name index.json -type f | wc -l)
[ "$expected" -gt 0 ] || die "v $DEMO_OUT/fhir nejsou žádné bundly"

patients=$(fhir_count Patient)
echo "pacienti v IRIS: $patients / $expected"
if [ "$patients" -lt "$expected" ]; then
  say "Nahrávám do IRIS (lékaři, pak pacienti; už nahrané se přeskočí)"
  backend_run -v "$APP_DIR/$DEMO_OUT:/app/out-demo:ro" -e LOAD_WORKERS="$LOAD_WORKERS" \
    backend sh -c 'python -m xml_parser load --input /app/out-demo/practitioners --base-url '"$FHIR_DOCKER"' \
        --user "$IRIS_USER" --password "$IRIS_PASSWORD" --workers 1 \
      && python -m xml_parser load --input /app/out-demo/fhir --base-url '"$FHIR_DOCKER"' \
        --user "$IRIS_USER" --password "$IRIS_PASSWORD" --workers "$LOAD_WORKERS"'
  patients=$(fhir_count Patient)
  echo "pacienti v IRIS: $patients / $expected"
  [ "$patients" -ge "$expected" ] || die "po nahrání je v IRIS jen $patients pacientů z $expected"
else
  echo "nahrávání: přeskočeno (data už jsou v IRIS)"
fi

# ---------------------------------------------------------------- 4. analyses
# Before the app start: a backend started afterwards reads the results at start, and a restart
# would interrupt its first-start work (seeding accounts, building the few-shot index).
say "Import analýz ($EXPORT_FILE)"
imported=0
if [ -f "$EXPORT_FILE" ]; then
  set +e
  imp=$(backend_run backend python /app/scripts/import_analyses.py - < "$EXPORT_FILE" 2>&1)
  imp_status=$?
  set -e
  printf '%s\n' "$imp"
  [ "$imp_status" -eq 0 ] || warn "import analýz hlásí chyby (výpis výše) – ostatní analýzy se naimportovaly"
  imported=$(printf '%s\n' "$imp" | sed -n 's/^Naimportováno: \([0-9]*\).*/\1/p' | head -n 1)
  imported=${imported:-0}
else
  warn "$EXPORT_FILE chybí – analýzy se nenaimportovaly (make deploy-vps-iris ho posílá z repa)"
fi

# ---------------------------------------------------------------- 5. app
say "Backend + frontend nad IRIS"
before=$(docker compose ps -q backend 2>/dev/null || true)
docker compose up -d
after=$(docker compose ps -q backend 2>/dev/null || true)
if [ "$imported" -gt 0 ] && [ -n "$before" ] && [ "$before" = "$after" ]; then
  docker compose restart backend >/dev/null   # unchanged container: reload the imported results
  echo "backend restartován kvůli $imported novým analýzám"
fi
wait_health() {
  local start=$SECONDS
  until curl -sf -m 10 "$HEALTH_URL" >/dev/null 2>&1; do
    if [ $((SECONDS - start)) -ge "$HEALTH_TIMEOUT" ]; then
      docker compose logs --tail 60 backend >&2 || true
      die "backend neodpovídá na $HEALTH_URL po ${HEALTH_TIMEOUT}s (výpis výše)"
    fi
    echo "čekám na backend… $((SECONDS - start))s"
    sleep 5
  done
}
wait_health
echo "backend běží"

# ---------------------------------------------------------------- 6. web
say "DuckDNS + nginx + certbot"
bash ./packaging/vps/deploy.sh --web-only

say "Stav"
status
if [ ${#WARNINGS[@]} -gt 0 ]; then
  echo
  echo "Upozornění:"
  printf '  - %s\n' "${WARNINGS[@]}"
fi
