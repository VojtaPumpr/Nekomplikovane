PYTHON ?= python3
ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
export PYTHONPATH := $(ROOT)/src:$(ROOT)/backend
CDC := $(PYTHON) -m cdc_harness
# XML zdroj pro parser; reálný dataset mimo repo: make build DATASET=/cesta/k/datasetu
DATASET ?= dataset
# Paralelní upload do IRIS; přenačtení existujících případů: make load FORCE=1
LOAD_WORKERS ?= 8

.PHONY: all parse build validate load stats spec test test-parser test-backend test-frontend test-iris test-e2e \
        install install-backend install-frontend up up-iris down seed seed-users dev-backend dev-frontend openapi demo-fixtures \
        splits labels-stats index-train eval baseline ablation iris-check clean docker-up docker-down jdbc-driver

all: build

# ---------------------------------------------------------------- XML -> FHIR parser (colleague)
parse:
	$(PYTHON) -m xml_parser parse --dataset $(DATASET) --out out

build:
	$(PYTHON) -m xml_parser build --dataset $(DATASET) --out out

validate:
	$(PYTHON) -m xml_parser validate --input out/fhir

load:
	$(PYTHON) -m xml_parser load --input out/fhir --base-url http://localhost:52773/fhir/r4 --workers $(LOAD_WORKERS) $(if $(FORCE),--force,)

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
	@echo "Přihlášení   lekar / demo   (dále lekar2, sestra, pacient, admin)"
	@echo "IRIS         ne – spusť: docker compose --profile iris up -d"
	@echo "Logy         docker compose logs -f backend"
	@echo ""
	@echo "Stav:"
	@docker compose ps

up-iris:  ## backend + frontend against a separate IRIS (`make docker-up`)
	docker compose -f docker-compose.yml -f docker-compose.iris.yml up --build -d
	@echo ""
	@echo "Aplikace     http://localhost:8080"
	@echo "Backend API  http://localhost:8000/api/health   (OpenAPI: http://localhost:8000/docs)"
	@echo "Přihlášení   lekar / demo   (dále lekar2, sestra, pacient, admin)"
	@echo "IRIS FHIR    http://localhost:52773/fhir/r4"
	@echo "IRIS DB      localhost:1972   (namespace FHIRSERVER, SuperUser/SYS)"
	@echo "Logy         docker compose logs -f backend"
	@[ "$$(docker inspect -f '{{.State.Running}}' iris-fhir 2>/dev/null)" = "true" ] || \
		echo "Pozor: kontejner iris-fhir neběží – spusť 'make docker-up'"
	@echo ""
	@echo "Stav:"
	@docker compose -f docker-compose.yml -f docker-compose.iris.yml ps


down:
	docker compose down

seed:  ## demo data (in-memory store with JSON persistence in data/store)
	$(PYTHON) scripts/seed_demo.py

seed-users:  ## demo accounts only (real patients come from IRIS FHIR)
	$(PYTHON) scripts/seed_demo.py --users-only

dev-backend:
	cd backend && $(PYTHON) -m uvicorn --factory app.main:create_app --reload --port 8000

dev-frontend:
	cd frontend && npx vite

openapi:  ## regenerate frontend TS types from the backend OpenAPI
	$(PYTHON) scripts/export_openapi.py && cd frontend && npm run gen:api

demo-fixtures:
	$(PYTHON) scripts/make_demo_fixtures.py

# ---------------------------------------------------------------- LLM harness / evaluation (real LLM: run by a human with LLM_API_KEY)
splits:
	$(CDC) make-splits

labels-stats:
	$(CDC) labels-stats

index-train:
	$(CDC) index-train

baseline:
	$(CDC) baseline --split test --out runs/baseline_test

eval:
	$(CDC) eval --split test --baseline runs/baseline_test --out runs/eval_test

ablation:
	$(CDC) ablation --split test --out runs/ablation_test

iris-check:
	$(PYTHON) scripts/iris_check.py

clean:
	rm -rf out

# ---------------------------------------------------------------- IRIS only (colleague's setup)
docker-up:
	docker/iris-fhir/start.sh

docker-down:
	docker/iris-fhir/stop.sh

JDBC_JAR := docker/iris-fhir/drivers/intersystems-jdbc-3.11.0.jar

jdbc-driver:
	mkdir -p docker/iris-fhir/drivers
	docker cp iris-fhir:/usr/irissys/dev/java/lib/1.8/intersystems-jdbc-3.11.0.jar docker/iris-fhir/drivers/
	@echo "IRIS JDBC driver: $(JDBC_JAR)"
