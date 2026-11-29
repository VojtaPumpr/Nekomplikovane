#!/usr/bin/env bash
# Runs ON the VPS (called from `make deploy-vps` after rsync).
# Builds backend + frontend in Docker, exposes the app through the host nginx
# at mezi-radky.duckdns.org (Let's Encrypt) and points DuckDNS at this VPS.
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

echo "== DuckDNS -> public IP of this VPS =="
mkdir -p "$HOME/duckdns"
cp scripts/duckdns-update.sh scripts/duckdns.env "$HOME/duckdns/"
chmod 700 "$HOME/duckdns"
chmod +x "$HOME/duckdns/duckdns-update.sh"
chmod 600 "$HOME/duckdns/duckdns.env"
bash "$HOME/duckdns/duckdns-update.sh"

echo "== nginx vhost =="
sudo cp packaging/vps/nginx-mezi-radky.conf /etc/nginx/sites-available/mezi-radky.conf
sudo ln -sf /etc/nginx/sites-available/mezi-radky.conf /etc/nginx/sites-enabled/mezi-radky.conf
sudo nginx -t
sudo systemctl reload nginx

if [ ! -d /etc/letsencrypt/live/mezi-radky.duckdns.org ]; then
  echo "== Let's Encrypt =="
  # Wait a moment for the DuckDNS record to propagate before the ACME challenge.
  for _ in $(seq 1 30); do
    if getent ahosts mezi-radky.duckdns.org >/dev/null 2>&1; then break; fi
    sleep 2
  done
  sudo certbot --nginx -d mezi-radky.duckdns.org --non-interactive --agree-tos \
    -m nesnupejtedrozdi@gmail.com --redirect
fi

echo
echo "Hotovo: https://mezi-radky.duckdns.org"
