from __future__ import annotations

import unittest
from pathlib import Path

from xml_parser.ingest import parse_dataset


DATASET = Path(__file__).resolve().parents[1] / "dataset"


class DatasetCountsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.issues = []
        cls.patients = parse_dataset(DATASET, issues=cls.issues)

    def test_files_and_documents(self) -> None:
        self.assertEqual(len(self.patients), 500)
        documents = [
            doc for patient in self.patients for doc in patient.operation.documents
        ]
        self.assertEqual(len(documents), 18970)

    def test_all_metadata_items_preserved(self) -> None:
        documents = [
            doc for patient in self.patients for doc in patient.operation.documents
        ]
        self.assertEqual(sum(len(doc.items) for doc in documents), 84373)
        self.assertEqual(
            sum(1 for doc in documents for item in doc.items if item.value == ""),
            2767,
        )

    def test_no_parsing_errors(self) -> None:
        errors = [issue for issue in self.issues if issue.severity == "error"]
        self.assertEqual(errors, [])

    def test_no_unknown_types_or_keys(self) -> None:
        documents = [
            doc for patient in self.patients for doc in patient.operation.documents
        ]
        self.assertEqual(len({doc.typ for doc in documents}), 16)
        self.assertEqual(len({item.key for doc in documents for item in doc.items}), 57)


if __name__ == "__main__":
    unittest.main()
