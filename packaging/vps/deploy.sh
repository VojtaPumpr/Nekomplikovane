#!/usr/bin/env bash
# Runs ON the VPS (called from `make deploy-vps` after rsync).
# Builds backend + frontend in Docker (in-memory storage), exposes the app through
# the host nginx at mezi-radky.duckdns.org (Let's Encrypt) and points DuckDNS here.
# IRIS variant: packaging/vps/deploy-iris.sh (`make deploy-vps-iris`).
set -euo pipefail

# `deploy.sh --web-only` (called from deploy-iris.sh): only DuckDNS + nginx + certbot,
# the containers are handled by the caller.
cd "$HOME/mezi-radky"

if [ "${1:-}" != "--web-only" ]; then
if [ ! -f .env ]; then
  # rsync no longer copies the developer's .env; keys and passwords live only here
  echo "== .env chybí – zakládám z .env.example (doplň hesla/klíč: nano ~/mezi-radky/.env) =="
  cp .env.example .env
  chmod 600 .env
fi

./packaging/vps/fewshot-env.sh

echo "== Docker compose (backend+frontend) =="
# Host 8080 is already taken by another project on this VPS, 8000/8081 are free.
# Bound to 127.0.0.1 only; traffic goes through the host nginx.
BACKEND_BIND=127.0.0.1: BACKEND_PORT=8000 \
FRONTEND_BIND=127.0.0.1: FRONTEND_PORT=8081 \
  docker compose up -d --build
fi

. ./packaging/vps/deploy-common.sh
setup_edge

echo
echo "Hotovo: https://mezi-radky.duckdns.org"
