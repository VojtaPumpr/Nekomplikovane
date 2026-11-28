from __future__ import annotations

import unittest
from pathlib import Path

from xml_parser.ingest import parse_patient_file
from xml_parser.mapping import ATC_CZ_SYS, ICD10_SYS, MKN10_SYS

from helpers import TempSpec, map_patient, resources_of_type


DATASET = Path(__file__).resolve().parents[1] / "dataset"
CASE = DATASET / "synthetic" / "SYN-0001_documents_content.xml"


class CodeSystemsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        issues = []
        patient = parse_patient_file(CASE, issues)
        assert patient is not None
        with TempSpec() as temp:
            cls.resources = map_patient(patient, temp.spec)

    def test_atc_uses_czech_national_code_system(self) -> None:
        medications = resources_of_type(self.resources, "MedicationRequest")
        self.assertTrue(medications)
        systems = set()
        for resource in medications:
            for coding in resource["medicationCodeableConcept"].get("coding", []):
                systems.add(coding["system"])
                self.assertTrue(coding["code"])
        self.assertEqual(systems, {ATC_CZ_SYS})

    def test_mkn10_uses_czech_national_code_system(self) -> None:
        codings = [
            coding
            for resource in resources_of_type(self.resources, "Condition")
            for coding in resource["code"].get("coding", [])
        ]
        self.assertTrue(codings)
        systems = {coding["system"] for coding in codings}
        self.assertIn(MKN10_SYS, systems)
        self.assertIn(ICD10_SYS, systems)
        icd10 = [
            coding for coding in codings if coding["system"] == ICD10_SYS
        ]
        self.assertTrue(icd10)
        self.assertEqual(icd10[0]["code"], "C25.0")
        self.assertTrue(icd10[0]["display"])


if __name__ == "__main__":
    unittest.main()
