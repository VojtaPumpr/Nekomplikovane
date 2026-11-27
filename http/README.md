# HTTP Client – FHIR R4

Requesty na FHIR server z IRIS for Health (Docker, `docker/iris-fhir/`).

## Spuštění

1. Nahoru do `docker/iris-fhir/start.sh` (nebo `make docker-up`) a počkat, až je server ready.
2. Otevřít `fhir.http`, vpravo nahoře vybrat prostředí **dev**.
3. Kliknout na šipku u requestu (nebo Ctrl+Enter).

## Proměnné

| Soubor | Git | Obsah |
|---|---|---|
| `http-client.env.json` | ano | `fhirBase`, `irisWeb`, `irisNamespace`, `fhirUser`, `patientId` |
| `http-client.private.env.json` | **ne** (gitignored) | `fhirPassword` |

Aktuální dev nastavení: `SuperUser` / `SYS`, namespace `FHIRSERVER`, endpoint `/fhir/r4`.
`/metadata` je bez auth, datové endpointy vyžadují Basic auth.

## Poznámky

- `_summary=count` vrací jen počty, `_elements=` zmenší odpověď.
- Pacient se hledá podle id `syn-0001` … `syn-0500`, případně `identifier=SYN-0001`.
- Pokud se změní heslo nebo port, uprav jen env soubory, requesty zůstávají stejné.
