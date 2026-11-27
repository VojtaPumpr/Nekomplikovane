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
            self.assertEqual(resource["code"]["text"], content)

    def test_neguje_is_mapped_but_text_is_unchanged(self) -> None:
        resource = self._allergy_resource("neguje")
        self.assertEqual(resource["code"]["text"], "neguje")
        self.assertEqual(
            resource["code"]["coding"],
            [{"system": "http://snomed.info/sct", "code": "716186003"}],
        )
        self.assertNotIn("clinicalStatus", resource)
        self.assertNotIn("verificationStatus", resource)
        self.assertNotIn("note", resource)

    def test_other_values_have_no_coding_and_are_not_split(self) -> None:
        for content in ("PNC - exantém", "jód - kopřivka", "Algifen"):
            resource = self._allergy_resource(content)
            self.assertNotIn("coding", resource["code"])
            self.assertEqual(resource["code"]["text"], content)


if __name__ == "__main__":
    unittest.main()
