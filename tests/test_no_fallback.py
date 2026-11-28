from __future__ import annotations

import json
import unittest
from pathlib import Path

from xml_parser.ingest import parse_dataset

from helpers import TempSpec, map_patient, resources_of_type


DATASET = Path(__file__).resolve().parents[1] / "dataset"


def _find_patient(patients, typ: str, predicate=None):
    for patient in patients:
        for doc in patient.operation.documents:
            if doc.typ == typ and (predicate is None or predicate(doc)):
                return patient, doc
    raise AssertionError(f"V datasetu není {typ}")


class NoFallbackTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.patients = parse_dataset(DATASET)

    def test_missing_datetime_of_document_has_no_date(self) -> None:
        patient, doc = _find_patient(
            self.patients, "AMB.Karta", lambda item: item.first_value("DateTimeofDocument") == ""
        )
        with TempSpec() as temp:
            resources = map_patient(patient, temp.spec)
        references = [
            resource
            for resource in resources_of_type(resources, "DocumentReference")
            if resource["type"]["text"] == "AMB.Karta"
        ]
        self.assertTrue(references)
        for resource in references:
            self.assertNotIn("date", resource)
            attachment = resource["content"][0]["attachment"]
            self.assertNotIn("contentType", attachment)
            self.assertNotIn("data", attachment)

    def test_mime_type_is_not_normalized(self) -> None:
        patient, doc = _find_patient(
            self.patients, "OPE.Protokol", lambda item: item.mime_type == "text/html"
        )
        with TempSpec() as temp:
            resources = map_patient(patient, temp.spec)
        attachments = [
            resource["content"][0]["attachment"]
            for resource in resources_of_type(resources, "DocumentReference")
            if resource["type"]["text"] == "OPE.Protokol"
        ]
        self.assertTrue(attachments)
        self.assertIn("text/html", {att["contentType"] for att in attachments})
        self.assertNotIn("text/plain; charset=utf-8", {att["contentType"] for att in attachments})

    def test_no_derived_clinical_data(self) -> None:
        patient, _ = _find_patient(self.patients, "INP.PrijmaciZprava")
        with TempSpec() as temp:
            resources = map_patient(patient, temp.spec)
        rendered = json.dumps(resources, ensure_ascii=False)
        for forbidden in (
            "http://snomed.info/sct",
            "BMI",
            "dindo",
            "Dindo",
            "Radiologické vyšetření",
            "Nespecifikovaná alergie",
            "Neuvedený lék",
        ):
            self.assertNotIn(forbidden, rendered)

        patient_resource = resources_of_type(resources, "Patient")[0]
        self.assertNotIn("gender", patient_resource)
        self.assertNotIn("birthDate", patient_resource)
        self.assertEqual(
            patient_resource["_birthDate"]["extension"][0]["valueCode"], "unknown"
        )
        self.assertEqual(
            patient_resource["name"][0]["extension"][0]["valueCode"], "unknown"
        )

    def test_source_name_is_kept_even_when_placeholder_like(self) -> None:
        patient, doc = _find_patient(
            self.patients,
            "RIS.Vysetreni",
            lambda item: item.first_value("NazevVysetreni") == "Vygenerováno",
        )
        with TempSpec() as temp:
            resources = map_patient(patient, temp.spec)
        procedures = resources_of_type(resources, "Procedure")
        matching = [
            procedure
            for procedure in procedures
            if procedure.get("code", {}).get("text") == "Vygenerováno"
        ]
        self.assertTrue(matching)


if __name__ == "__main__":
    unittest.main()
