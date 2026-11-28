#!/usr/bin/env bash
# DuckDNS dynamic DNS update client.
#
# Runs on the VPS. Reports the configured IP (DUCKDNS_IP, here the Tailscale IP
# of the local machine) to DuckDNS so mezi-radky.duckdns.org points at it.
# Without DUCKDNS_IP, DuckDNS uses the public IP of the caller (the VPS).
#
# Credentials live in scripts/duckdns.env (kept in git per team decision).
# On the VPS the script is copied to $HOME/duckdns/ together with duckdns.env.
set -euo pipefail

DIR="${DUCKDNS_DIR:-$HOME/duckdns}"
ENV_FILE="${DUCKDNS_ENV_FILE:-$DIR/duckdns.env}"

if [ ! -f "$ENV_FILE" ]; then
  echo "Chybí $ENV_FILE (zkopírujte scripts/duckdns.env z repozitáře)." >&2
  exit 1
fi
# shellcheck disable=SC1090
. "$ENV_FILE"

DOMAINS="${DUCKDNS_DOMAINS:?DUCKDNS_DOMAINS není nastaveno}"
TOKEN="${DUCKDNS_TOKEN:?DUCKDNS_TOKEN není nastaven}"

IP_ARG=""
if [ -n "${DUCKDNS_IP:-}" ]; then
  IP_ARG="&ip=${DUCKDNS_IP}"
fi

URL="https://www.duckdns.org/update?domains=${DOMAINS}&token=${TOKEN}${IP_ARG}&verbose=true"

RESPONSE="$(curl -ksS --max-time 30 "$URL")"
echo "$(date -Is) ${RESPONSE}"

case "$RESPONSE" in
  OK*|*NOCHANGE*) ;;
  *) echo "DuckDNS update selhal: $RESPONSE" >&2; exit 1 ;;
esac
