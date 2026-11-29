#!/usr/bin/env bash
# Runs ON the VPS from the deploy scripts: decides FEWSHOT (few-shot via IRIS Vector Search)
# once and writes it to .env, so nobody has to do it by hand. Only with STORAGE_BACKEND=iris
# (memory mode has no vector index) and only with enough RAM for IRIS + the e5 model.
# An existing FEWSHOT line in .env is never changed (edit it manually to override).
set -euo pipefail
cd "$HOME/mezi-radky"

grep -q '^FEWSHOT=' .env && { echo "few-shot: $(grep '^FEWSHOT=' .env) (z .env)"; exit 0; }
if ! grep -q '^STORAGE_BACKEND=iris' .env; then
  # FEWSHOT=0 se nezapisuje: po pozdějším přepnutí na IRIS by navždy zůstal vypnutý.
  echo "few-shot: úložiště není IRIS – FEWSHOT se nenastavuje"
  exit 0
fi
mem_gb=$(free -g | awk '/^Mem:/{print $2}')
if [ "${mem_gb:-0}" -ge 8 ]; then
  echo "FEWSHOT=1" >> .env
  echo "few-shot: zapnuto (RAM ${mem_gb} GB) – index v IRIS se naplní sám při prvním startu backendu"
else
  echo "FEWSHOT=0" >> .env
  echo "few-shot: vypnuto (RAM ${mem_gb} GB < 8 GB pro IRIS + model e5); zapnout: FEWSHOT=1 v .env"
fi
