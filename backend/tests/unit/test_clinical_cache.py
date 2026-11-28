"""ClinicalService nesmí při výpisu/hledání pacientů dělat dotaz na každého zvlášť."""

from __future__ import annotations

import unittest

from app.services.clinical import ClinicalService

PSEUDONYM = "https://mezi-radky.duckdns.org/fhir/sid/pseudonym"


class StubFhir:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []
        self.gets: list[tuple[str, str]] = []

    def search(self, resource_type: str, **params):
        self.calls.append((resource_type, params))
        if resource_type == "Patient":
            return [
                {"resourceType": "Patient", "id": "syn-0001", "name": [{"text": "SYN-0001"}]},
                {"resourceType": "Patient", "id": "syn-0002", "name": [{"text": "SYN-0002"}]},
            ]
        if resource_type == "Encounter":
            return [
                {
                    "resourceType": "Encounter",
                    "id": "enc-syn-0001",
                    "subject": {"reference": "Patient/syn-0001"},
                    "identifier": [{"system": PSEUDONYM, "value": "SYN-0001"}],
                    "period": {"start": "2020-01-03"},
                },
                {
                    "resourceType": "Encounter",
                    "id": "enc-syn-0002",
                    "subject": {"reference": "Patient/syn-0002"},
                    "identifier": [{"system": PSEUDONYM, "value": "SYN-0002"}],
                    "period": {"start": "2020-02-03"},
                },
            ]
        return []

    def get(self, resource_type: str, rid: str):
        self.gets.append((resource_type, rid))
        return None


class ClinicalCacheTest(unittest.TestCase):
    def test_patients_and_encounters_are_searched_once(self) -> None:
        fhir = StubFhir()
        clinical = ClinicalService(fhir)

        first = clinical.patients()
        second = clinical.patients()
        self.assertEqual([p["id"] for p in first], ["syn-0001", "syn-0002"])
        self.assertEqual(first, second)
        self.assertEqual([c[0] for c in fhir.calls], ["Patient"])

        found = clinical.search("SYN-0002")
        self.assertEqual([p["id"] for p in found], ["syn-0002"])
        self.assertEqual([c[0] for c in fhir.calls], ["Patient", "Encounter"])

        # second search must not hit FHIR again
        clinical.search("syn")
        self.assertEqual([c[0] for c in fhir.calls], ["Patient", "Encounter"])
        self.assertEqual(fhir.gets, [])  # case_ids uses cached patients, not GET per patient

    def test_invalidate_forces_reload(self) -> None:
        fhir = StubFhir()
        clinical = ClinicalService(fhir)
        clinical.patients()
        clinical.encounters("syn-0001")
        self.assertEqual([c[0] for c in fhir.calls], ["Patient", "Encounter"])

        clinical.invalidate()
        clinical.patients()
        self.assertEqual([c[0] for c in fhir.calls], ["Patient", "Encounter", "Patient"])


if __name__ == "__main__":
    unittest.main()
