"""IRIS connection settings (env). Requires ``intersystems-irispython`` (optional dependency)."""

from __future__ import annotations

import os


def iris_settings() -> dict:
    return {
        "host": os.environ.get("IRIS_HOST", "localhost"),
        "port": int(os.environ.get("IRIS_PORT", "1972")),
        "namespace": os.environ.get("IRIS_NAMESPACE", "FHIRSERVER"),
        "user": os.environ.get("IRIS_USER", "SuperUser"),
        "password": os.environ.get("IRIS_PASSWORD", "SYS"),
        "fhir_url": os.environ.get("IRIS_FHIR_URL", "http://localhost:52773/fhir/r4"),
    }


def connect():
    import iris  # intersystems-irispython

    s = iris_settings()
    return iris.connect(f"{s['host']}:{s['port']}/{s['namespace']}", s["user"], s["password"])
