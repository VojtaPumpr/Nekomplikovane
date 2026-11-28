PYTHON ?= python3
ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
export PYTHONPATH := $(ROOT)/src:$(ROOT)/backend
CDC := $(PYTHON) -m cdc_harness

.PHONY: all parse build validate load stats spec test test-parser test-backend test-frontend test-iris test-e2e \
        install install-backend install-frontend up down seed dev-backend dev-frontend openapi demo-fixtures \
        splits labels-stats index-train eval baseline ablation iris-check clean docker-up docker-down jdbc-driver

all: build

# ---------------------------------------------------------------- XML -> FHIR parser (colleague)
parse:
	$(PYTHON) -m xml_parser parse --dataset dataset --out out

build:
	$(PYTHON) -m xml_parser build --dataset dataset --out out

validate:
	$(PYTHON) -m xml_parser validate --input out/fhir

load:
	$(PYTHON) -m xml_parser load --input out/fhir --base-url http://localhost:52773/fhir/r4

stats:
	$(PYTHON) -m xml_parser stats --dataset dataset

spec:
	$(PYTHON) -m xml_parser spec --dataset dataset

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
up:  ## IRIS + backend + frontend (http://localhost:8080)
	docker compose up --build -d

down:
	docker compose down

seed:  ## demo data (in-memory store with JSON persistence in data/store)
	$(PYTHON) scripts/seed_demo.py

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
