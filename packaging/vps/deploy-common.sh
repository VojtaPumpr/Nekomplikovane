#!/usr/bin/env bash
# Sdílený tail pro deploy*.sh na VPS: DuckDNS + host nginx vhost + Let's Encrypt.
# Použití:  . ./packaging/vps/deploy-common.sh && setup_edge
set -euo pipefail

setup_edge() {
  cd "$HOME/mezi-radky"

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
}
