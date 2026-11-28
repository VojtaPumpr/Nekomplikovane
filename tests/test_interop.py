from __future__ import annotations

import unittest
from pathlib import Path

from xml_parser.build import make_bundle
from xml_parser.ingest import parse_patient_file

from helpers import TempSpec, map_patient, resources_of_type


DATASET = Path(__file__).resolve().parents[1] / "dataset"
CASE = DATASET / "synthetic" / "SYN-0001_documents_content.xml"

EU_PROFILE_PREFIX = "http://hl7.eu/fhir/base/StructureDefinition/"
VITALSIGNS_PROFILE = "http://hl7.org/fhir/StructureDefinition/vitalsigns"
LOINC_SYS = "http://loinc.org"
UCUM_SYS = "http://unitsofmeasure.org"
CATEGORY_SYS = "http://terminology.hl7.org/CodeSystem/observation-category"


class InteropTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        issues = []
        patient = parse_patient_file(CASE, issues)
        assert patient is not None
        with TempSpec() as temp:
            cls.patient = patient
            cls.resources = map_patient(patient, temp.spec)
            cls.bundle = make_bundle(
                patient, cls.resources, temp.spec.base_url, spec=temp.spec
            )

    def test_all_resources_and_bundle_are_czech(self) -> None:
        self.assertEqual(self.bundle.get("language"), "cs")
        for resource in self.resources:
            self.assertEqual(resource.get("language"), "cs", resource["id"])

    def test_all_resources_have_generated_narrative(self) -> None:
        for resource in self.resources:
            narrative = resource.get("text")
            self.assertIsNotNone(narrative, resource["id"])
            self.assertEqual(narrative["status"], "generated")
            self.assertTrue(
                narrative["div"].startswith(
                    '<div xmlns="http://www.w3.org/1999/xhtml" '
                    'xml:lang="cs" lang="cs">'
                ),
                resource["id"],
            )

    def test_vitals_use_loinc_ucum_and_vitalsigns_profile(self) -> None:
        observations = resources_of_type(self.resources, "Observation")
        self.assertTrue(observations)
        for resource in observations:
            category = resource["category"][0]["coding"][0]
            self.assertEqual(category["system"], CATEGORY_SYS)
            self.assertEqual(category["code"], "vital-signs")
            self.assertIn(VITALSIGNS_PROFILE, resource["meta"]["profile"])
            if resource["code"]["coding"][0]["code"] == "85354-9":
                components = {
                    component["code"]["coding"][0]["code"]: component
                    for component in resource["component"]
                }
                self.assertEqual(set(components), {"8480-6", "8462-4"})
                for component in components.values():
                    quantity = component["valueQuantity"]
                    self.assertEqual(quantity["system"], UCUM_SYS)
                    self.assertEqual(quantity["code"], "mm[Hg]")
                continue
            coding = resource["code"]["coding"]
            self.assertEqual(coding[0]["system"], LOINC_SYS, resource["id"])
            quantity = resource["valueQuantity"]
            self.assertEqual(quantity["system"], UCUM_SYS)
            self.assertTrue(quantity["unit"])
            self.assertTrue(quantity["code"])

    def test_eu_profiles_are_declared_where_conformant(self) -> None:
        expected = {
            "Patient": "patient-eu-core",
            "Condition": "condition-eu-core",
            "Procedure": "procedure-eu-core",
            "MedicationRequest": "medicationRequest-eu-core",
            "AllergyIntolerance": "allergyIntolerance-eu-core",
        }
        for resource in self.resources:
            profile = expected.get(resource["resourceType"])
            if profile is None:
                profiles = resource.get("meta", {}).get("profile", [])
                self.assertFalse(
                    any(value.startswith(EU_PROFILE_PREFIX) for value in profiles),
                    resource["id"],
                )
                continue
            self.assertIn(
                f"{EU_PROFILE_PREFIX}{profile}",
                resource.get("meta", {}).get("profile", []),
                resource["id"],
            )

    def test_diagnostic_report_does_not_claim_eu_profile(self) -> None:
        for resource in resources_of_type(self.resources, "DiagnosticReport"):
            profiles = resource.get("meta", {}).get("profile", [])
            self.assertFalse(
                any(profile.startswith(EU_PROFILE_PREFIX) for profile in profiles),
                resource["id"],
            )

    def test_encounter_identifier_is_pseudonym(self) -> None:
        encounters = resources_of_type(self.resources, "Encounter")
        self.assertEqual(len(encounters), 1)
        identifier = encounters[0]["identifier"][0]
        self.assertEqual(identifier["value"], "SYN-0001")
        self.assertTrue(identifier["system"].endswith("/sid/pseudonym"))

    def test_bundle_contains_typ_dokumentu_code_system(self) -> None:
        code_systems = [
            entry["resource"]
            for entry in self.bundle["entry"]
            if entry["resource"]["resourceType"] == "CodeSystem"
        ]
        self.assertEqual(len(code_systems), 1)
        code_system = code_systems[0]
        self.assertTrue(code_system["url"].endswith("/CodeSystem/typ-dokumentu"))
        self.assertEqual(code_system["content"], "fragment")
        codes = {concept["code"] for concept in code_system["concept"]}
        self.assertIn("AMB.Karta", codes)
        self.assertIn("RCP.Lek", codes)


if __name__ == "__main__":
    unittest.main()
