# IRIS for Health + FHIR R4

Konfigurace vychází z `FHIR-AI-Hackathon-Kit/docker-iris-fhir`.

## Co je potřeba

- Docker s dostatkem místa (image má řádově GB).
- Volné porty `1972` (native API) a `52773` (web/FHIR).
- Vytvořený `out/fhir` (udělá `start.sh` nebo `make build`).

## Spuštění

```bash
make build
make docker-up
make load
```

`start.sh`:

1. sestaví a spustí kontejner `iris-fhir`,
2. počká na IRIS,
3. přes `irispython` spustí `setup_fhir.py`,
4. `setup_fhir.py` vytvoří namespace `FHIRSERVER` a endpoint `/fhir/r4`.

Data se nahrávají až `make load` (hostitelský Python, REST).

## Konfigurace

| Co | Hodnota |
|---|---|
| image | `intersystems/irishealth-community:latest-cd` |
| container | `iris-fhir` |
| FHIR endpoint | `http://localhost:52773/fhir/r4` |
| namespace | `FHIRSERVER` |
| uživatel / heslo | `SuperUser` / `SYS` |
| durable data | named volume `iris-fhir_iris-data` |
| bundly | `out/fhir` → `/home/irisowner/dev/data/fhir` (read-only) |
| CallIn služba | `merge.cpf` |

## Zastavení

```bash
make docker-down
```

Named volume zůstává, takže data v IRIS přežijí restart. Pro úplné smazání:

```bash
docker compose -f docker/iris-fhir/docker-compose.yml down -v
```

Kdyby setup skončil chybou `There is already an instance installed for endpoint
/fhir/r4` (např. po přerušeném předchozím běhu), je nejrychlejší nechat
vytvořit čistý durable volume pomocí `down -v` a spustit `make docker-up`
znovu.
