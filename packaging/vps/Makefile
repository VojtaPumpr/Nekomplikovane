# Nasazení backendu+frontendu na VPS a namíření mezi-radky.duckdns.org na VPS.
#
# Included from the root Makefile:
#     include $(ROOT)/packaging/vps/Makefile
#
# Použití: make deploy-vps   (SSH host "vps" z ~/.ssh/config, adresář ~/mezi-radky)
VPS_DIR := $(patsubst %/,%,$(dir $(abspath $(lastword $(MAKEFILE_LIST)))))
VPS_ROOT := $(abspath $(VPS_DIR)/../..)
VPS_HOST ?= vps
VPS_PATH ?= mezi-radky

# .env se NEkopíruje: serverový .env (klíče, hesla) se spravuje jen na VPS a lokální .env
# vývojáře (např. s osobním LLM klíčem) se tak nikdy nedostane na server.
RSYNC_EXCLUDES := --exclude .env --exclude .git --exclude node_modules --exclude .android-sdk --exclude .claude \
	--exclude out --exclude data --exclude runs --exclude .idea \
	--exclude frontend/node_modules --exclude frontend/dist --exclude frontend/test-results \
	--exclude packaging/desktop/node_modules --exclude packaging/desktop/build --exclude packaging/desktop/dist \
	--exclude packaging/android/.gradle --exclude packaging/android/app/build --exclude packaging/android/dist \
	--exclude __pycache__ --exclude .pytest_cache

.PHONY: deploy-vps vps-status vps-logs vps-down

deploy-vps:  ## rsync + Docker build + nginx + certbot + DuckDNS na VPS
	rsync -az --delete $(RSYNC_EXCLUDES) "$(VPS_ROOT)/" "$(VPS_HOST):$(VPS_PATH)/"
	ssh $(VPS_HOST) 'cd $(VPS_PATH) && ./packaging/vps/deploy.sh'

vps-status:
	ssh $(VPS_HOST) 'cd $(VPS_PATH) && docker compose ps'

vps-logs:
	ssh $(VPS_HOST) 'cd $(VPS_PATH) && docker compose logs -f backend frontend'

vps-down:
	ssh $(VPS_HOST) 'cd $(VPS_PATH) && docker compose down'
