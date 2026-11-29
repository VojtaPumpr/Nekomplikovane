# Nasazení backendu+frontendu na VPS a namíření mezi-radky.duckdns.org na VPS.
#
# Included from the root Makefile:
#     include $(ROOT)/packaging/vps/Makefile
#
# Použití: make deploy-vps-iris   aplikace nad IRIS + 500 demo pacientů + export analýz (packaging/vps/README.md)
#          make deploy-vps        původní nasazení bez IRIS (demo data v paměti)
# SSH host "vps" z ~/.ssh/config, adresář ~/mezi-radky
VPS_DIR := $(patsubst %/,%,$(dir $(abspath $(lastword $(MAKEFILE_LIST)))))
VPS_ROOT := $(abspath $(VPS_DIR)/../..)
VPS_HOST ?= vps
VPS_PATH ?= mezi-radky

# .env se NEkopíruje: serverový .env (klíče, hesla) se spravuje jen na VPS a lokální .env
# vývojáře (např. s osobním LLM klíčem) se tak nikdy nedostane na server.
RSYNC_EXCLUDES := --exclude .env --exclude .git --exclude node_modules --exclude .android-sdk --exclude .claude \
	--exclude out --exclude out-demo --exclude data --exclude runs --exclude .deploy-state --exclude .idea \
	--exclude frontend/node_modules --exclude frontend/dist --exclude frontend/test-results \
	--exclude packaging/desktop/node_modules --exclude packaging/desktop/build --exclude packaging/desktop/dist \
	--exclude packaging/android/.gradle --exclude packaging/android/app/build --exclude packaging/android/dist \
	--exclude __pycache__ --exclude .pytest_cache

.PHONY: deploy-vps deploy-vps-iris vps-iris-status vps-status vps-logs vps-down

# Export analýz (gitignored runs/ se rsyncem neposílá – jde zvlášť)
VPS_EXPORT := $(VPS_ROOT)/runs/export/analyzy.json

deploy-vps:  ## rsync + Docker build + nginx + certbot + DuckDNS na VPS (memory storage)
	rsync -az --delete $(RSYNC_EXCLUDES) "$(VPS_ROOT)/" "$(VPS_HOST):$(VPS_PATH)/"
	ssh $(VPS_HOST) 'cd $(VPS_PATH) && ./packaging/vps/deploy.sh'

deploy-vps-iris:  ## rsync + IRIS (500 demo pacientů) + import analýz + aplikace nad IRIS na VPS
	@[ -f "$(VPS_EXPORT)" ] || echo "POZOR: $(VPS_EXPORT) chybí – analýzy se nenaimportují (git pull / make export-analyses)"
	rsync -az --delete $(RSYNC_EXCLUDES) "$(VPS_ROOT)/" "$(VPS_HOST):$(VPS_PATH)/"
	@if [ -f "$(VPS_EXPORT)" ]; then \
		ssh $(VPS_HOST) 'mkdir -p $(VPS_PATH)/runs/export' && \
		rsync -az "$(VPS_EXPORT)" "$(VPS_HOST):$(VPS_PATH)/runs/export/analyzy.json" && echo "analyzy.json odeslán"; \
	fi
	ssh $(VPS_HOST) 'cd $(VPS_PATH) && bash ./packaging/vps/deploy-iris.sh'

vps-iris-status:  ## pacienti v IRIS, naimportované analýzy, backend, porty IRIS
	ssh $(VPS_HOST) 'cd $(VPS_PATH) && bash ./packaging/vps/deploy-iris.sh --status'

vps-status:
	ssh $(VPS_HOST) 'cd $(VPS_PATH) && docker compose --profile iris ps'

vps-logs:
	ssh $(VPS_HOST) 'cd $(VPS_PATH) && docker compose --profile iris logs -f backend frontend'

vps-down:  ## zastaví aplikaci i IRIS na VPS (data ve volume iris-fhir_iris-data zůstávají)
	ssh $(VPS_HOST) 'cd $(VPS_PATH) && docker compose --profile iris down'
