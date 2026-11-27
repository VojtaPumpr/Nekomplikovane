from __future__ import annotations

import json
import unittest
from pathlib import Path

from xml_parser.ingest import parse_patient_bytes
from xml_parser.spec import SpecManager

from helpers import TempSpec, map_patient, resources_of_type


XML_TEMPLATE = """<?xml version='1.0' encoding='UTF-8'?>
<PatientDocuments rc="">
  <Operation op_start="D+0 09:00:00" op_end="D+0 10:00:00"
             window_start="D-1 08:00:00" window_end="D+30 10:00:00"
             DTPrijeti="D-1 08:00:00" DTPropusteni="D+5 10:00:00">
    <REDCap dg="C250" op_date_start="D+0" op_time_start="09:00"
            op_date_end="D+0" op_time_end="10:00"/>
    <Document TypDokumentu="{typ}" Reason="date in window"
              DateStart="D+0 09:00:00" DateEnd="D+0 10:00:00">
      <Metadata>
        <Item Key="NewKey">hodnota</Item>
      </Metadata>
      <Note>note</Note>
      <Content>obsah</Content>
    </Document>
  </Operation>
</PatientDocuments>
"""


class UnknownSpecTest(unittest.TestCase):
    def _patient(self, typ: str):
        issues = []
        patient = parse_patient_bytes(
            XML_TEMPLATE.format(typ=typ).encode("utf-8"),
            Path("SYN-9999_documents_content.xml"),
            issues,
        )
        self.assertIsNotNone(patient)
        self.assertEqual([issue for issue in issues if issue.severity == "error"], [])
        return patient

    def test_unknown_type_and_key_are_added_to_spec(self) -> None:
        patient = self._patient("NEW.Type")
        with TempSpec() as temp:
            issues = temp.spec.register_patients([patient])
            codes = {issue.code for issue in issues}
            self.assertIn("unknown-document-type", codes)
            self.assertIn("unknown-item-key", codes)

            entry = temp.spec.document_types["types"]["NEW.Type"]
            self.assertEqual(entry["status"], "unmapped")
            self.assertEqual(entry["resources"], [])
            self.assertEqual(temp.spec.item_keys["keys"]["NewKey"]["status"], "unmapped")

            resources = map_patient(patient, temp.spec)
            self.assertEqual(
                {resource["resourceType"] for resource in resources},
                {"Patient", "Encounter", "Condition"},
            )

            temp.spec.save()
            reloaded = SpecManager(temp.path, update=False)
            self.assertIn("NEW.Type", reloaded.document_types["types"])
            self.assertIn("NewKey", reloaded.item_keys["keys"])

    def test_unknown_key_is_preserved_as_raw_metadata(self) -> None:
        patient = self._patient("INP.Epikriza")
        with TempSpec() as temp:
            temp.spec.register_patients([patient])
            resources = map_patient(patient, temp.spec)
            documents = resources_of_type(resources, "DocumentReference")
            self.assertEqual(len(documents), 1)
            rendered = json.dumps(documents[0], ensure_ascii=False)
            self.assertIn("NewKey", rendered)
            self.assertIn("hodnota", rendered)


if __name__ == "__main__":
    unittest.main()
