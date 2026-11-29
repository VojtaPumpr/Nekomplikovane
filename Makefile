PYTHON ?= python3
ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
export PYTHONPATH := $(ROOT)/src:$(ROOT)/backend
CDC := $(PYTHON) -m cdc_harness
# XML zdroj pro parser; reálný dataset mimo repo: make build DATASET=/cesta/k/datasetu
DATASET ?= dataset
# Paralelní upload do IRIS; přenačtení existujících případů: make load FORCE=1
LOAD_WORKERS ?= 8
# Credentials pro FHIR load; na serveru je přepiš v .env (nasourcované env má přednost)
IRIS_USER ?= SuperUser
IRIS_PASSWORD ?= SYS
# Dataset pro kompletní obnovu: make renew_all
RENEW_DATASET ?= dataset/synthetic

.PHONY: all parse build validate load stats spec test test-parser test-backend test-frontend test-iris test-e2e \
        install install-backend install-frontend up up-iris down seed seed-users seed-doctor dev-backend dev-frontend openapi feedback-export demo-fixtures \
        demo-dataset build-demo load-demo select-demo index-train-iris index-train-docker few-shot-check analyze-demo app-reload export-analyses import-analyses setup-fhir splits labels-stats index-train eval baseline ablation dev-set eval-dev-smoke baseline-dev eval-dev eval-dev-replay ablation-dev guard-final iris-check clean docker-up docker-down reset-iris reset-patients renew_all jdbc-driver \
        test-cases fixtures-test build-test seed-test-analyses renew_test \
        split-cases fixtures-split build-split seed-split-analyses renew_split renew_demo \
        fixtures-split-force build-split-force ensure-iris load-split seed-split-analyses-run guard-split

all: build

# Desktop (Electron) a Android cíle jsou v samostatných Makefile,
# ať je balení na jednom místě.
include $(ROOT)/packaging/desktop/Makefile
include $(ROOT)/packaging/android/Makefile
include $(ROOT)/packaging/vps/Makefile

# ---------------------------------------------------------------- XML -> FHIR parser (colleague)
parse:
	$(PYTHON) -m xml_parser parse --dataset $(DATASET) --out out

build:
	$(PYTHON) -m xml_parser build --dataset $(DATASET) --out out

validate:
	$(PYTHON) -m xml_parser validate --input out/fhir

load:
	$(PYTHON) -m xml_parser load --input out/fhir --base-url http://localhost:52773/fhir/r4 --workers $(LOAD_WORKERS) \
		--user "$(IRIS_USER)" --password "$(IRIS_PASSWORD)" $(if $(FORCE),--force,)

# ---------------------------------------------------------------- demo dataset (smyšlené identity)
# documentation/demo_dataset.md – dataset_demo/ = dataset/synthetic + smyšlená jména, RČ, data 2022–2025, oddělení, lékaři.
DEMO_SEED ?= 2026
DEMO_FROM ?= 2022-01-01
DEMO_TO ?= 2025-12-31

demo-dataset:  ## přegeneruje dataset_demo/ z dataset/synthetic (deterministicky, DEMO_SEED)
	$(PYTHON) scripts/make_demo_dataset.py --seed $(DEMO_SEED) --from $(DEMO_FROM) --to $(DEMO_TO)

build-demo:  ## dataset_demo/ → FHIR Bundly v out-demo/fhir (parser + smyšlené identity)
	$(PYTHON) -m xml_parser build --dataset dataset_demo --out out-demo
	$(PYTHON) scripts/enrich_demo_fhir.py --fhir out-demo/fhir --identities dataset_demo/identities.csv

load-demo:  ## nahraje out-demo do IRIS (nejdřív lékaře); přes už nahraná původní data: make load-demo FORCE=1
	$(PYTHON) -m xml_parser load --input out-demo/practitioners --base-url http://localhost:52773/fhir/r4 --workers 1 \
		--user "$(IRIS_USER)" --password "$(IRIS_PASSWORD)"
	$(PYTHON) -m xml_parser load --input out-demo/fhir --base-url http://localhost:52773/fhir/r4 --workers $(LOAD_WORKERS) \
		--user "$(IRIS_USER)" --password "$(IRIS_PASSWORD)" $(if $(FORCE),--force,)

# ---------------------------------------------------------------- analýzy demo dat skutečným modelem
# documentation/analyzy_demo.md – lokálně s vlastním klíčem (.env), výsledky se exportují do souboru
# a na serveru se importují (server klíč na zobrazení nepotřebuje). Běží v kontejneru backendu nad IRIS.
CASES ?= dataset_demo/vyber_analyzy.csv
ANALYZE_WORKERS ?= 2
EXPORT_FILE ?= runs/export/analyzy.json
# Compose layout pro host-side cíle (import-analyses, index-train-docker, app-reload …).
# Pořadí: příkazová řádka/env > .env > default (samostatný IRIS z `make docker-up`).
IRIS_COMPOSE := $(or $(IRIS_COMPOSE),$(shell sed -n 's/^IRIS_COMPOSE=//p' .env | tr -d "\"'"),-f docker-compose.yml -f docker-compose.iris.yml)
# Analýza a export běží na hostiteli v .venv (jako evaluace, documentation/testovani.md): klíč je jen
# v proměnné terminálu, few-shot embedding model (sentence-transformers) je jen v .venv, logy volání
# zůstávají v runs/llm_logs. Import běží v kontejneru backendu (na serveru není .venv).
# Kontejner nemá bind mounty (soubory s právy 600 v něm nejsou čitelné) – soubor jde na stdin.
BACKEND_RUN = docker compose $(IRIS_COMPOSE) run --rm --no-deps --build -T
IRIS_ENV = STORAGE_BACKEND=iris

select-demo:  ## vybere 50 demo případů pro analýzu (train split, všechny stupně) → dataset_demo/vyber_analyzy.csv
	$(PYTHON) scripts/select_demo_sample.py

index-train-iris:  ## few-shot index (train split) do IRIS vector search – jednou; potřebuje pip install sentence-transformers
	$(IRIS_ENV) $(CDC) index-train

index-train-docker:  ## few-shot index do IRIS z kontejneru backendu (server; image s FEWSHOT=1 v .env)
	FEWSHOT=1 $(BACKEND_RUN) backend python -m cdc_harness index-train

few-shot-check:  ## ověří few-shot v kontejneru backendu: počet případů v IRIS indexu + načtení modelu
	FEWSHOT=1 $(BACKEND_RUN) backend python -c "from app.container import Container; r = Container().retriever(); \
		print('few-shot OK, index:', r.index.count(), 'případů') if r else (print('few-shot NEDOSTUPNÝ (index nebo sentence-transformers)'), exit(1))"

# Klíč z proměnné prostředí terminálu: export LLM_API_KEY="$$(cat ~/api_keys/cuni_litellm)".
# Hotové hospitalizace se přeskakují; FORCE=1 je analyzuje znovu (nová verze výsledku, stará zůstane).
# Bez few-shot indexu skript skončí; analýza bez few-shot: make analyze-demo NO_FEW_SHOT=1.
analyze-demo:  ## analyzuje vybrané demo případy skutečným LLM s few-shot z IRIS; LIMIT=5 na zkoušku
	@[ -n "$$LLM_API_KEY" ] || { echo 'Chybí klíč: export LLM_API_KEY="$$(cat ~/api_keys/cuni_litellm)" (jen v tomto terminálu)'; exit 1; }
	$(IRIS_ENV) ANALYSIS_WORKERS=$(ANALYZE_WORKERS) $(PYTHON) scripts/seed_test_analyses.py --real-llm $(if $(FORCE),,--skip-existing) \
		--timeout 172800 --cases "$(CASES)" $(if $(NO_FEW_SHOT),,--require-few-shot) $(if $(LIMIT),--limit $(LIMIT),); \
	status=$$?; $(MAKE) --no-print-directory app-reload; exit $$status

# Běžící backend drží data aplikace načtená od startu – po zápisu jiným procesem (analýzy) ho restartuj.
app-reload:  ## restart backendu (make up-iris), aby ukázal výsledky zapsané skriptem do IRIS
	@if docker compose $(IRIS_COMPOSE) ps -q backend 2>/dev/null | grep -q .; then \
		docker compose $(IRIS_COMPOSE) restart backend >/dev/null && echo "Backend restartován – výsledky jsou vidět v aplikaci (http://localhost:8080)."; \
	else echo "Aplikace neběží – spusť make up-iris."; fi

export-analyses:  ## hotové analýzy z IRIS → $(EXPORT_FILE) (bez klíče); jen vybrané: CASES=…
	$(IRIS_ENV) $(PYTHON) scripts/export_analyses.py --out "$(EXPORT_FILE)" --cases "$(CASES)"

import-analyses:  ## naimportuje $(EXPORT_FILE) do IRIS v kontejneru backendu (klíč není potřeba); DRY=1 jen kontrola
	$(BACKEND_RUN) backend python /app/scripts/import_analyses.py - $(if $(DRY),--dry-run,) < "$(EXPORT_FILE)"
	$(if $(DRY),,$(MAKE) --no-print-directory app-reload)  # běžící backend drží app.Store v paměti od startu

#stats:
#	$(PYTHON) -m xml_parser stats --dataset $(DATASET)

spec:
	$(PYTHON) -m xml_parser spec --dataset $(DATASET)

# ---------------------------------------------------------------- install
install: install-backend install-frontend

install-backend:
	$(PYTHON) -m pip install -r backend/requirements.txt

install-frontend:
	cd frontend && npm ci

# ---------------------------------------------------------------- tests (default: no IRIS, no network, no model download)
test: test-parser test-backend test-frontend

test-parser:
	$(PYTHON) -m unittest discover -s tests

test-backend:
	cd backend && STORAGE_BACKEND=memory $(PYTHON) -m pytest -q

test-frontend:
	cd frontend && npx tsc -b --noEmit && npx vitest run

test-iris:  ## needs a running IRIS (make docker-up)
	cd backend && STORAGE_BACKEND=iris $(PYTHON) -m pytest -q -m iris -o addopts=""

test-e2e:
	cd frontend && npx playwright test

# ---------------------------------------------------------------- app
up:  ## backend + frontend (http://localhost:8080); IRIS needs --profile iris
	docker compose up --build -d
	@echo ""
	@echo "Aplikace     http://localhost:8080"
	@echo "Backend API  http://localhost:8000/api/health   (OpenAPI: http://localhost:8000/docs)"
	@echo "Přihlášení   lekar / demo   (po make seed-users i lekar2, sestra, pacient, admin, vedeni)"
	@echo "IRIS         ne – spusť: docker compose --profile iris up -d"
	@echo "Logy         docker compose logs -f backend"
	@echo ""
	@echo "Stav:"
	@docker compose ps

up-iris:  ## backend + frontend against a separate IRIS (`make docker-up`)
	docker compose $(IRIS_COMPOSE) up --build -d
	@echo ""
	@echo "Aplikace     http://localhost:8080"
	@echo "Backend API  http://localhost:8000/api/health   (OpenAPI: http://localhost:8000/docs)"
	@echo "Přihlášení   lekar / demo   (po make seed-users i lekar2, sestra, pacient, admin, vedeni)"
	@echo "IRIS FHIR    http://localhost:52773/fhir/r4"
	@echo "IRIS DB      localhost:1972   (namespace FHIRSERVER, SuperUser/SYS)"
	@echo "Logy         docker compose logs -f backend"
	@[ "$$(docker inspect -f '{{.State.Running}}' iris-fhir 2>/dev/null)" = "true" ] || \
		echo "Pozor: kontejner iris-fhir neběží – spusť 'make docker-up'"
	@echo ""
	@echo "Stav:"
	@docker compose $(IRIS_COMPOSE) ps


down:
	docker compose $(IRIS_COMPOSE) down

seed:  ## demo data (in-memory store with JSON persistence in data/store)
	$(PYTHON) scripts/seed_demo.py

seed-users:  ## demo accounts only (real patients come from IRIS FHIR)
	$(PYTHON) scripts/seed_demo.py --users-only

seed-doctor:  ## test doctor + management account in IRIS (lekar / demo, vedeni / demo), no demo patients
	docker compose $(IRIS_COMPOSE) run --rm --no-deps backend \
		python /app/scripts/seed_demo.py --users-only --only-user lekar --only-user vedeni

dev-backend:
	cd backend && $(PYTHON) -m uvicorn --factory app.main:create_app --reload --port 8000

dev-frontend:
	cd frontend && npx vite

openapi:  ## regenerate frontend TS types from the backend OpenAPI
	$(PYTHON) scripts/export_openapi.py && cd frontend && npm run gen:api

feedback-export:  ## zpětná vazba lékařů (potvrzení, změny stupně, odebrané citace) → runs/feedback/*.jsonl
	$(PYTHON) scripts/export_feedback.py

demo-fixtures:
	$(PYTHON) scripts/make_demo_fixtures.py

# ---------------------------------------------------------------- LLM harness / evaluation (real LLM: run by a human with LLM_API_KEY)
splits:
	$(CDC) make-splits

labels-stats:
	$(CDC) labels-stats

index-train:
	$(CDC) index-train

# ---- Testování (návod: documentation/testovani.md)
# Ladí se na DEV sadě (eval/dev_cases.txt, 50 případů z trainu). Test (151) jen jednou na konci: FINAL=1.
TS := $(shell date +%Y%m%d_%H%M)
DEV_CASES_FILE := eval/dev_cases.txt
DEV_CASES = $(shell grep -v '^[#]' $(DEV_CASES_FILE) | sed 's/ .*//' | paste -sd, -)
SMOKE_CASES = $(shell grep -v '^[#]' $(DEV_CASES_FILE) | sed 's/ .*//' | awk 'NR%5==1' | paste -sd, -)
NAME ?= run
PREV ?=
WORKERS ?= 2
RUN ?=
EVAL_ARGS ?=

dev-set:  ## jednou: pevná dev sada z trainu -> eval/dev_cases.txt
	$(PYTHON) scripts/make_dev_set.py

eval-dev-smoke:  ## 10 dev případů, rychlý režim (1 běh), bez few-shot – ověří běh, čas a tokeny
	$(CDC) eval --split train --cases $(SMOKE_CASES) --mode fast --no-few-shot --workers $(WORKERS) --out runs/$(TS)_dev_smoke $(EVAL_ARGS)

baseline-dev:  ## zero-shot baseline na dev sadě (srovnávací bod pro ladění)
	$(CDC) baseline --split train --cases $(DEV_CASES) --workers $(WORKERS) --out runs/baseline_dev

eval-dev:  ## pipeline na dev sadě: make eval-dev NAME=popis_zmeny PREV=runs/<předchozí běh>
	$(CDC) eval --split train --cases $(DEV_CASES) --workers $(WORKERS) \
		$(if $(wildcard runs/baseline_dev/metrics.json),--baseline runs/baseline_dev,) \
		$(if $(PREV),--previous $(PREV),) --out runs/$(TS)_dev_$(NAME) $(EVAL_ARGS)

# Replay: znovu vyhodnotí uložené odpovědi modelu z běhu REPLAY_OF s aktuálními pravidly / citacemi /
# agregací – bez volání LLM, zdarma, za pár sekund. Změny promptu tím ověřit NELZE.
REPLAY_OF ?= $(lastword $(sort $(wildcard runs/2*_dev_v[0-9]*)))
eval-dev-replay:  ## make eval-dev-replay REPLAY_OF=runs/<běh> NAME=popis
	$(PYTHON) scripts/replay_fixtures.py --run $(REPLAY_OF) --out runs/replay_$(notdir $(REPLAY_OF))
	$(CDC) eval --split train --cases $(DEV_CASES) --fake-llm runs/replay_$(notdir $(REPLAY_OF)) --no-few-shot \
		--previous $(REPLAY_OF) --out runs/$(TS)_dev_replay_$(NAME) $(EVAL_ARGS)

ablation-dev:  ## ablace na dev sadě (full / bez few-shot / N=1)
	$(CDC) ablation --split train --cases $(DEV_CASES) --workers $(WORKERS) --out runs/$(TS)_ablation_dev

guard-final:
	@if [ "$(FINAL)" != "1" ]; then \
		echo "STOP: tohle běží na TEST splitu – ten je jen pro finální měření se zmrazenou konfigurací." >&2; \
		echo "      Ladění: make eval-dev. Finální měření: make baseline FINAL=1 / make eval FINAL=1 / make ablation FINAL=1" >&2; \
		exit 1; \
	fi

baseline: guard-final
	$(CDC) baseline --split test --workers $(WORKERS) --out runs/baseline_test

eval: guard-final  ## finální měření; 2. opakování: make eval FINAL=1 RUN=2
	$(CDC) eval --split test --workers $(WORKERS) --baseline runs/baseline_test --out runs/eval_test$(if $(RUN),_$(RUN),) $(EVAL_ARGS)

ablation: guard-final
	$(CDC) ablation --split test --workers $(WORKERS) --baseline runs/baseline_test --out runs/ablation_test

iris-check:
	$(PYTHON) scripts/iris_check.py

clean:
	rm -rf out

# ---------------------------------------------------------------- IRIS only (colleague's setup)
docker-up:
	docker/iris-fhir/start.sh

docker-down:
	docker/iris-fhir/stop.sh

setup-fhir:  ## nainstaluje FHIR server v běžícím kontejneru iris-fhir (idempotentní; /opt kopie z image)
	docker exec iris-fhir irispython /opt/setup_fhir.py

reset-iris:  ## !!! smaže všechna data IRIS (volume) a spustí čistý FHIR server (YES=1 bez dotazu)
	@if [ "$(YES)" != "1" ]; then \
		printf "Smaže se volume iris-fhir_iris-data (pacienti, uživatelé, reviews). Pokračovat? [y/N] "; \
		read ans; [ "$$ans" = "y" ] || { echo "Zrušeno."; exit 1; }; \
	fi
	docker compose $(IRIS_COMPOSE) down
	docker compose -f docker/iris-fhir/docker-compose.yml down
	docker volume rm -f iris-fhir_iris-data
	$(MAKE) docker-up
	rm -f "$(STATE_DIR)"/*.loaded "$(STATE_DIR)"/*.analyses 2>/dev/null || true

# Backend pro reset pacientů (u zastavené aplikace vynuť RESET_BACKEND=iris).
RESET_BACKEND ?= $(shell docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' \
	$$(docker compose ps -q backend 2>/dev/null) 2>/dev/null | sed -n 's/^STORAGE_BACKEND=//p' | head -n1)
ifeq ($(strip $(RESET_BACKEND)),)
RESET_BACKEND := memory
endif

reset-patients:  ## !!! smaže pacienty a jejich klinická data; účty zůstanou (YES=1 bez dotazu, DRY_RUN=1 jen spočítá)
	@if [ "$(YES)" != "1" ]; then \
		printf "Smaže se vše o pacientech (dokumenty, analýzy, revize), uživatelské účty zůstanou. Pokračovat? [y/N] "; \
		read ans; [ "$$ans" = "y" ] || { echo "Zrušeno."; exit 1; }; \
	fi
	@docker compose stop backend frontend >/dev/null 2>&1 || true
	@if [ "$(RESET_BACKEND)" = "iris" ]; then $(MAKE) docker-up; fi
	docker compose $(if $(filter iris,$(RESET_BACKEND)),$(IRIS_COMPOSE),) run --build --rm --no-deps backend \
		python /app/scripts/reset_patients.py --yes $(if $(DRY_RUN),--dry-run,)
	@if [ "$(RESET_BACKEND)" = "iris" ]; then $(MAKE) up-iris; else $(MAKE) up; fi

renew_all:  ## !!! kompletní obnova: čistá IRIS + data z dataset/synthetic + lékař + aplikace
	$(MAKE) reset-iris YES=1
	$(MAKE) build DATASET=$(RENEW_DATASET)
	$(MAKE) load
	$(MAKE) seed-users
	$(MAKE) up-iris

# Split pro demo/evaluaci. Demo = train (test zůstává čistý pro `make eval`).
SPLIT ?= train
# Analýzy při seedování: fast = 1 běh (rychlé demo), full = 5 běhů
SEED_ANALYSIS_MODE ?= fast
# Paralelní analýzy při seedování; výchozí 2 v aplikaci je pro 349 případů málo.
SEED_ANALYSIS_WORKERS ?= 6

# Stav pro inkrementální renew (fingerprinty vstupů a nahraných dat)
STATE_DIR := out/.renew
FIXTURES_DIR := backend/tests/fixtures/llm_$(SPLIT)
FIXTURES_FP := $(STATE_DIR)/$(SPLIT).fixtures
BUILD_FP := $(STATE_DIR)/$(SPLIT).build
LOADED_FP := $(STATE_DIR)/$(SPLIT).loaded
ANALYSES_FP := $(STATE_DIR)/$(SPLIT).analyses

# Test split se do aplikace nenahrává, dokud neproběhne finální evaluace (test je held-out).
# Vědomé přebití: make renew_test ALLOW_TEST_SHOWCASE=1
guard-split:
	@if [ "$(SPLIT)" = "test" ] && [ "$(ALLOW_TEST_SHOWCASE)" != "1" ]; then \
		echo "STOP: SPLIT=test nahraje testové případy (s odpověďmi odvozenými z labelů) do aplikace." >&2; \
		echo "      Test je vyhrazený pro finální evaluaci (make eval). Až po ní: ALLOW_TEST_SHOWCASE=1" >&2; \
		exit 1; \
	fi

split-cases: guard-split
	$(PYTHON) scripts/cases_for_split.py --split $(SPLIT) --out out/$(SPLIT)_cases.txt

fixtures-split: split-cases  ## fixtures pro SPLIT; přegeneruje jen při změně labels/splits/XML
	@mkdir -p "$(STATE_DIR)"; fp=$$($(PYTHON) scripts/renew_check.py fingerprint fixtures --split $(SPLIT)) || exit 1; \
	if [ -d "$(FIXTURES_DIR)" ] && [ -f "$(FIXTURES_FP)" ] && [ "$$(cat "$(FIXTURES_FP)")" = "$$fp" ]; then \
		echo "fixtures $(SPLIT): beze změny"; \
	else \
		$(MAKE) fixtures-split-force SPLIT=$(SPLIT) || exit 1; echo "$$fp" > "$(FIXTURES_FP)"; \
	fi

fixtures-split-force:
	docker compose $(IRIS_COMPOSE) run --build --rm --no-deps \
		--user "$$(id -u):$$(id -g)" \
		backend python /app/scripts/make_test_fixtures.py \
			--split $(SPLIT) --out /app/backend/tests/fixtures/llm_$(SPLIT)

build-split: split-cases  ## XML → FHIR jen pro případy ze splits.csv; přebuildí jen při změně vstupů
	@mkdir -p "$(STATE_DIR)"; fp=$$($(PYTHON) scripts/renew_check.py fingerprint build --split $(SPLIT)) || exit 1; \
	if [ -f out/fhir/index.json ] && [ -f "$(BUILD_FP)" ] && [ "$$(cat "$(BUILD_FP)")" = "$$fp" ]; then \
		echo "build $(SPLIT): beze změny"; \
	else \
		$(MAKE) build-split-force SPLIT=$(SPLIT) || exit 1; echo "$$fp" > "$(BUILD_FP)"; \
	fi

build-split-force:
	$(PYTHON) -m xml_parser build --dataset $(DATASET) --out out --cases-file out/$(SPLIT)_cases.txt

ensure-iris:  ## rozhodne, zda je potřeba reset IRIS (jiný split / neběží)
	@mkdir -p "$(STATE_DIR)"; \
	status=$$($(PYTHON) scripts/renew_check.py iris --split $(SPLIT)); \
	case "$$status" in \
		ok) echo "IRIS: split $(SPLIT) už je nahraný";; \
		empty) echo "IRIS: prázdná – nahraju data";; \
		missing) echo "IRIS/FHIR neběží – startuji"; $(MAKE) docker-up || exit 1; \
			status=$$($(PYTHON) scripts/renew_check.py iris --split $(SPLIT)); \
			if [ "$$status" != "ok" ] && [ "$$status" != "empty" ]; then \
				echo "IRIS: jiný split ($$status) – reset"; $(MAKE) reset-iris YES=1 || exit 1; \
			fi;; \
		*) echo "IRIS: jiný split ($$status) – reset"; $(MAKE) reset-iris YES=1 || exit 1;; \
	esac

load-split:  ## nahraje jen při změně buildu nebo prázdné IRIS; force jen při změně dat
	@mkdir -p "$(STATE_DIR)"; build_fp=$$(cat "$(BUILD_FP)" 2>/dev/null); loaded_fp=$$(cat "$(LOADED_FP)" 2>/dev/null); \
	status=$$($(PYTHON) scripts/renew_check.py iris --split $(SPLIT)); \
	if [ "$$status" = "ok" ] && [ -n "$$build_fp" ] && [ "$$build_fp" = "$$loaded_fp" ]; then \
		echo "IRIS data odpovídají buildu – přeskakuji load"; \
	elif [ "$$status" = "ok" ] || [ "$$status" = "empty" ]; then \
		force=""; \
		if [ "$$status" = "ok" ] && [ -n "$$loaded_fp" ] && [ "$$loaded_fp" != "$$build_fp" ]; then force="FORCE=1"; fi; \
		$(MAKE) load $$force || exit 1; echo "$$build_fp" > "$(LOADED_FP)"; \
	else \
		echo "IRIS obsahuje jiný split – spusť nejdřív make ensure-iris" >&2; exit 1; \
	fi

seed-split-analyses:  ## analýzy s citacemi; při nezměněných fixtures jen doplní chybějící
	@mkdir -p "$(STATE_DIR)"; combo="$$(cat "$(BUILD_FP)" 2>/dev/null)/$$(cat "$(FIXTURES_FP)" 2>/dev/null)"; \
	prev=$$(cat "$(ANALYSES_FP)" 2>/dev/null); \
	if [ "$$combo" = "$$prev" ]; then args="--skip-existing"; else args=""; fi; \
	$(MAKE) seed-split-analyses-run SPLIT=$(SPLIT) ARGS="$$args" || exit 1; \
	echo "$$combo" > "$(ANALYSES_FP)"

seed-split-analyses-run:
	docker compose $(IRIS_COMPOSE) run --rm --no-deps \
		-e LLM_MODE=fake -e ANALYSIS_MODE=$(SEED_ANALYSIS_MODE) \
		-e LLM_FIXTURES=/app/backend/tests/fixtures/llm_$(SPLIT) \
		-e ANALYSIS_WORKERS=$(SEED_ANALYSIS_WORKERS) \
		backend python /app/scripts/seed_test_analyses.py --timeout 1800 $(ARGS)

renew_split:  ## inkrementální obnova splitu: změní jen to, co se skutečně změnilo
	$(MAKE) guard-split SPLIT=$(SPLIT)
	$(MAKE) ensure-iris SPLIT=$(SPLIT)
	$(MAKE) fixtures-split SPLIT=$(SPLIT)
	$(MAKE) build-split SPLIT=$(SPLIT)
	$(MAKE) load-split SPLIT=$(SPLIT)
	$(MAKE) seed-doctor
	$(MAKE) seed-split-analyses SPLIT=$(SPLIT)
	$(MAKE) up-iris

renew_demo:  ## !!! demo nad train splitem (test zůstává čistý pro evaluaci)
	$(MAKE) renew_split SPLIT=train

renew_test:  ## !!! test showcase (label-derived fixtures; NENÍ evaluace; jen s ALLOW_TEST_SHOWCASE=1 po finální evaluaci)
	$(MAKE) renew_split SPLIT=test

# aliasy pro starší názvy
test-cases:
	$(MAKE) split-cases SPLIT=test

fixtures-test:
	$(MAKE) fixtures-split SPLIT=test

build-test:
	$(MAKE) build-split SPLIT=test

seed-test-analyses:
	$(MAKE) seed-split-analyses SPLIT=test

JDBC_JAR := docker/iris-fhir/drivers/intersystems-jdbc-3.11.0.jar

jdbc-driver:
	mkdir -p docker/iris-fhir/drivers
	docker cp iris-fhir:/usr/irissys/dev/java/lib/1.8/intersystems-jdbc-3.11.0.jar docker/iris-fhir/drivers/
	@echo "IRIS JDBC driver: $(JDBC_JAR)"
