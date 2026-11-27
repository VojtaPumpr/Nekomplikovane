from __future__ import annotations

import unittest
from pathlib import Path

from xml_parser.build import build_all
from xml_parser.ingest import parse_dataset
from xml_parser.timeanchor import get_timezone, parse_anchor
from xml_parser.validate import validate_bundle

from helpers import TempSpec


DATASET = Path(__file__).resolve().parents[1] / "dataset"


class BuildTest(unittest.TestCase):
    def test_limited_build_validates_without_errors(self) -> None:
        with TempSpec() as temp:
            patients = parse_dataset(DATASET, limit=5)
            results, issues, stats = build_all(
                patients,
                spec=temp.spec,
                anchor=parse_anchor(temp.spec.anchor),
                tz=get_timezone(temp.spec.timezone),
                base_url=temp.spec.base_url,
                version=temp.spec.version,
            )
            self.assertEqual(len(results), 5)
            self.assertGreater(stats["resources"], 0)
            validation_issues = []
            for result in results:
                self.assertEqual(result.bundle["type"], "transaction")
                self.assertTrue(result.bundle["entry"])
                validation_issues.extend(
                    validate_bundle(result.bundle, f"{result.pseudonym}.json")
                )
            errors = [
                issue
                for issue in issues + validation_issues
                if issue.severity == "error"
            ]
            self.assertEqual(errors, [])

    def test_every_document_resource_has_source_metadata_extension(self) -> None:
        with TempSpec() as temp:
            patients = parse_dataset(DATASET, limit=5)
            results, _, _ = build_all(
                patients,
                spec=temp.spec,
                anchor=parse_anchor(temp.spec.anchor),
                tz=get_timezone(temp.spec.timezone),
                base_url=temp.spec.base_url,
                version=temp.spec.version,
            )
            source_metadata = f"{temp.spec.base_url}/StructureDefinition/source-metadata"
            primary_types = {
                "DocumentReference",
                "DiagnosticReport",
                "ServiceRequest",
                "MedicationRequest",
                "AllergyIntolerance",
            }
            for result in results:
                for resource in result.resources:
                    if resource["resourceType"] in {"Patient", "Encounter"}:
                        continue
                    if resource["resourceType"] == "Procedure" and resource["id"].startswith(
                        "proc-surg-"
                    ):
                        continue
                    if resource["resourceType"] in primary_types or resource[
                        "resourceType"
                    ] == "Procedure":
                        urls = [ext.get("url") for ext in resource.get("extension", [])]
                        self.assertIn(source_metadata, urls, resource["id"])


if __name__ == "__main__":
    unittest.main()
