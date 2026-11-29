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
	--exclude out-demo --exclude __pycache__ --exclude .pytest_cache

.PHONY: deploy-vps deploy-vps-iris vps-status vps-iris-status vps-logs vps-down

deploy-vps:  ## rsync + Docker build + nginx + certbot + DuckDNS na VPS (memory storage)
	rsync -az --delete $(RSYNC_EXCLUDES) "$(VPS_ROOT)/" "$(VPS_HOST):$(VPS_PATH)/"
	ssh $(VPS_HOST) 'cd $(VPS_PATH) && ./packaging/vps/deploy.sh'

deploy-vps-iris:  ## rsync + IRIS FHIR + demo data + aplikace nad IRIS na VPS (idempotentní, nemaže data)
	rsync -az --delete $(RSYNC_EXCLUDES) "$(VPS_ROOT)/" "$(VPS_HOST):$(VPS_PATH)/"
	ssh $(VPS_HOST) 'cd $(VPS_PATH) && ./packaging/vps/deploy-iris.sh'

vps-status:
	ssh $(VPS_HOST) 'cd $(VPS_PATH) && docker compose --profile iris ps'

vps-iris-status:  ## počet pacientů v IRIS + health backendu na VPS
	ssh $(VPS_HOST) 'cd $(VPS_PATH) && set -a && . ./.env && set +a && \
		curl -s -u "$$IRIS_USER:$$IRIS_PASSWORD" "http://127.0.0.1:52773/fhir/r4/Patient?_summary=count" && echo && \
		curl -s http://127.0.0.1:8000/api/health && echo'

vps-logs:
	ssh $(VPS_HOST) 'cd $(VPS_PATH) && docker compose --profile iris logs -f backend frontend'

vps-down:  ## zastaví aplikaci i IRIS na VPS (data ve volume iris-fhir_iris-data zůstávají)
	ssh $(VPS_HOST) 'cd $(VPS_PATH) && docker compose --profile iris down'
