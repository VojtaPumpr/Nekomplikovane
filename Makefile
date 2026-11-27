PYTHON ?= python3
export PYTHONPATH := src

.PHONY: all parse build validate load stats spec test clean docker-up docker-down jdbc-driver

all: build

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

test:
	$(PYTHON) -m unittest discover -s tests -v

clean:
	rm -rf out

docker-up:
	docker/iris-fhir/start.sh

docker-down:
	docker/iris-fhir/stop.sh

JDBC_JAR := docker/iris-fhir/drivers/intersystems-jdbc-3.11.0.jar

jdbc-driver:
	mkdir -p docker/iris-fhir/drivers
	docker cp iris-fhir:/usr/irissys/dev/java/lib/1.8/intersystems-jdbc-3.11.0.jar docker/iris-fhir/drivers/
	@echo "IRIS JDBC driver: $(JDBC_JAR)"
	@echo "V PyCharm: Settings -> Database -> Drivers -> + -> Custom JARs -> vyber tento soubor"
	@echo "Class: com.intersystems.jdbc.IRISDriver"
