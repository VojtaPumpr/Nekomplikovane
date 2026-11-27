#!/usr/bin/env bash
# Fresh in-memory backend with demo seed (fake LLM) for the Playwright smoke test.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
export STORAGE_BACKEND=memory LLM_MODE=fake DATA_DIR="$(mktemp -d)" PYTHONPATH="$REPO/backend:$REPO/src"
python3 "$REPO/scripts/seed_demo.py"
cd "$REPO/backend"
exec python3 -m uvicorn --factory app.main:create_app --port "${E2E_BACKEND_PORT:-8001}"
