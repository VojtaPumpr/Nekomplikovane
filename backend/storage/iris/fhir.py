from __future__ import annotations

import httpx

from .connection import iris_settings


def _check(r: httpx.Response) -> None:
    """raise_for_status with the server's OperationOutcome text (IRIS explains a 400 there)."""
    try:
        r.raise_for_status()
    except httpx.HTTPStatusError as exc:
        detail = r.text[:1500] if r.content else ""
        raise httpx.HTTPStatusError(f"{exc} – {detail}", request=exc.request, response=exc.response) from None


class IrisFhirRepository:
    """FHIR REST client for the IRIS for Health FHIR server (versioning done by the server)."""

    def __init__(self, base_url: str, user: str, password: str, timeout: float = 30.0):
        self.base_url = base_url.rstrip("/")
        self._http = httpx.Client(auth=(user, password), timeout=timeout,
                                  headers={"Content-Type": "application/fhir+json", "Accept": "application/fhir+json"})

    @classmethod
    def from_env(cls) -> "IrisFhirRepository":
        s = iris_settings()
        return cls(s["fhir_url"], s["user"], s["password"])

    def put(self, resource: dict) -> dict:
        r = self._http.put(f"{self.base_url}/{resource['resourceType']}/{resource['id']}", json=resource)
        _check(r)
        return r.json() if r.content else resource

    def put_bundle(self, bundle: dict) -> list[dict]:
        r = self._http.post(self.base_url, json=bundle)
        _check(r)
        return [e.get("resource", {}) for e in r.json().get("entry", [])]

    def get(self, resource_type: str, rid: str) -> dict | None:
        r = self._http.get(f"{self.base_url}/{resource_type}/{rid}")
        if r.status_code in (404, 410):
            return None
        _check(r)
        return r.json()

    def history(self, resource_type: str, rid: str) -> list[dict]:
        r = self._http.get(f"{self.base_url}/{resource_type}/{rid}/_history")
        _check(r)
        entries = [e["resource"] for e in r.json().get("entry", []) if "resource" in e]
        return sorted(entries, key=lambda x: int(x.get("meta", {}).get("versionId", "0")))

    def search(self, resource_type: str, **params: str) -> list[dict]:
        out: list[dict] = []
        url = f"{self.base_url}/{resource_type}"
        query = {**params, "_count": "500"}
        while url:
            r = self._http.get(url, params=query)
            _check(r)
            data = r.json()
            # skip OperationOutcome entries (search.mode = outcome), keep only matches
            out += [
                e["resource"]
                for e in data.get("entry", [])
                if e.get("resource", {}).get("resourceType") == resource_type
            ]
            url = next((link["url"] for link in data.get("link", []) if link.get("relation") == "next"), None)
            query = None
        return out
