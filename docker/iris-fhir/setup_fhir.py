"""Vytvoří FHIR R4 server v IRIS for Health.

Spouští se uvnitř kontejneru přes ``irispython setup_fhir.py``. Data se
nenahrávají zde; k tomu slouží ``python -m xml_parser load`` na hostiteli.

Skript běží v embedded Pythonu IRIS, takže se nepřipojuje přes
``iris.connect``; namespace se přepíná pomocí ``%SYSTEM.Process`` a třídy
se volají přes ``iris.cls``.
"""

from __future__ import annotations

import iris

FHIR_NAMESPACE = "FHIRSERVER"
FHIR_ENDPOINT = "/fhir/r4"
STRATEGY = "HS.FHIRServer.Storage.JsonAdvSQL.InteractionsStrategy"
METADATA = "hl7.fhir.r4.core@4.0.1"


def create_fhir_server(overwrite: bool = False) -> None:
    iris.system.Process.SetNamespace("HSLIB")
    exists = iris.cls("%SYS.Namespace").Exists(FHIR_NAMESPACE)
    if not exists:
        iris.cls("HS.Util.Installer.Foundation").Install(FHIR_NAMESPACE)

    iris.system.Process.SetNamespace(FHIR_NAMESPACE)
    exists = iris.cls("HS.FHIRServer.ServiceInstance").ExistsByUrl(FHIR_ENDPOINT)
    if exists and not overwrite:
        print("FHIR server already exists, skipping...")
        return
    if exists and overwrite:
        print("FHIR server exists, overwriting...")
        iris.cls("HS.FHIRServer.Installer").UninstallInstance(FHIR_ENDPOINT)
    iris.cls("HS.FHIRServer.Installer").InstallNamespace()
    iris.cls("HS.FHIRServer.Installer").InstallInstance(
        FHIR_ENDPOINT,
        STRATEGY,
        METADATA,
    )
    print(f"FHIR server ready: http://localhost:52773{FHIR_ENDPOINT}")


if __name__ == "__main__":
    create_fhir_server()
