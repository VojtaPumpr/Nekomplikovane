from __future__ import annotations

import json
import unittest
from pathlib import Path


IG_DIR = Path(__file__).resolve().parents[1] / "src" / "xml_parser" / "ig"
BASE = "https://mezi-radky.duckdns.org/fhir"


class LocalIgTest(unittest.TestCase):
    def test_source_extensions_are_defined(self) -> None:
        for sid in (
            "source-file",
            "source-field",
            "source-relative-datetime",
            "source-metadata",
        ):
            path = IG_DIR / f"StructureDefinition-{sid}.json"
            self.assertTrue(path.exists(), path)
            definition = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(definition["resourceType"], "StructureDefinition")
            self.assertEqual(definition["type"], "Extension")
            self.assertEqual(definition["url"], f"{BASE}/StructureDefinition/{sid}")

    def test_typ_dokumentu_code_system_is_published(self) -> None:
        path = IG_DIR / "CodeSystem-typ-dokumentu.json"
        self.assertTrue(path.exists())
        code_system = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(code_system["resourceType"], "CodeSystem")
        self.assertEqual(code_system["url"], f"{BASE}/CodeSystem/typ-dokumentu")
        codes = {concept["code"] for concept in code_system["concept"]}
        self.assertIn("AMB.Karta", codes)
        self.assertIn("RCP.Lek", codes)

    def test_package_points_to_fhir_r4(self) -> None:
        package = json.loads((IG_DIR / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(package["fhirVersions"], ["4.0.1"])


if __name__ == "__main__":
    unittest.main()
