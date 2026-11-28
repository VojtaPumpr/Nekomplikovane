from __future__ import annotations

import unittest
from pathlib import Path

from xml_parser.ingest import parse_dataset

from helpers import TempSpec, map_patient, resources_of_type


DATASET = Path(__file__).resolve().parents[1] / "dataset"


class AllergyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.patients = parse_dataset(DATASET)

    def _allergy_resource(self, content: str) -> dict:
        for patient in self.patients:
            for doc in patient.operation.documents:
                if doc.typ == "PAC.Alergie" and doc.content == content:
                    with TempSpec() as temp:
                        resources = map_patient(patient, temp.spec)
                    allergies = resources_of_type(resources, "AllergyIntolerance")
                    self.assertEqual(len(allergies), 1)
                    return allergies[0]
        self.fail(f"V datasetu není PAC.Alergie s obsahem {content!r}")

    def test_all_content_values_are_exact(self) -> None:
        for content in ("neguje", "PNC - exantém", "jód - kopřivka", "Algifen"):
            resource = self._allergy_resource(content)
            self.assertEqual(resource["code"], {"text": content})
            self.assertNotIn("clinicalStatus", resource)
            self.assertNotIn("verificationStatus", resource)
            self.assertNotIn("note", resource)


if __name__ == "__main__":
    unittest.main()
