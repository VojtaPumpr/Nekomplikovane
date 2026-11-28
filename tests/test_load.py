"""Testy dávkového nahrávání do FHIR (bez skutečného serveru)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from xml_parser import load as load_mod


def _write_bundle(directory: Path, name: str, patient_id: str) -> Path:
    path = directory / name
    bundle = {
        "resourceType": "Bundle",
        "type": "transaction",
        "entry": [
            {
                "resource": {
                    "resourceType": "Patient",
                    "id": patient_id,
                },
                "request": {"method": "PUT", "url": f"Patient/{patient_id}"},
            }
        ],
    }
    path.write_text(json.dumps(bundle), encoding="utf-8")
    return path


class PatientIdTest(unittest.TestCase):
    def test_reads_patient_id(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_bundle(Path(tmp), "SYN-0001.json", "syn-0001")
            self.assertEqual(load_mod._patient_id(path), "syn-0001")

    def test_missing_patient_returns_none(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "empty.json"
            path.write_text(json.dumps({"resourceType": "Bundle", "entry": []}), encoding="utf-8")
            self.assertIsNone(load_mod._patient_id(path))


class LoadDirectoryTest(unittest.TestCase):
    def test_skips_existing_and_loads_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            _write_bundle(directory, "SYN-0001.json", "syn-0001")
            _write_bundle(directory, "SYN-0002.json", "syn-0002")

            def fake_exists(path: Path, *args) -> bool:
                return path.name == "SYN-0001.json"

            def fake_load(path: Path, *args, **kwargs) -> load_mod.LoadResult:
                return load_mod.LoadResult(path=path, status=201, entries=1)

            with mock.patch.object(load_mod, "_already_loaded", side_effect=fake_exists), \
                 mock.patch.object(load_mod, "load_bundle", side_effect=fake_load) as upload:
                results = load_mod.load_directory(directory, "http://fhir", workers=2)

            self.assertEqual([r.path.name for r in results], ["SYN-0001.json", "SYN-0002.json"])
            self.assertTrue(results[0].skipped)
            self.assertFalse(results[1].skipped)
            upload.assert_called_once()
            self.assertEqual(upload.call_args.args[0].name, "SYN-0002.json")

    def test_force_uploads_everything(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            _write_bundle(directory, "SYN-0001.json", "syn-0001")
            _write_bundle(directory, "SYN-0002.json", "syn-0002")

            def fake_load(path: Path, *args, **kwargs) -> load_mod.LoadResult:
                return load_mod.LoadResult(path=path, status=201, entries=1)

            with mock.patch.object(load_mod, "_already_loaded", return_value=True) as exists, \
                 mock.patch.object(load_mod, "load_bundle", side_effect=fake_load) as upload:
                results = load_mod.load_directory(directory, "http://fhir", workers=2, force=True)

            exists.assert_not_called()
            self.assertEqual(upload.call_count, 2)
            self.assertTrue(all(not result.skipped for result in results))

    def test_one_failure_does_not_stop_others(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            _write_bundle(directory, "SYN-0001.json", "syn-0001")
            _write_bundle(directory, "SYN-0002.json", "syn-0002")

            def fake_load(path: Path, *args, **kwargs) -> load_mod.LoadResult:
                if path.name == "SYN-0001.json":
                    raise RuntimeError("HTTP 500")
                return load_mod.LoadResult(path=path, status=201, entries=1)

            with mock.patch.object(load_mod, "_already_loaded", return_value=False), \
                 mock.patch.object(load_mod, "load_bundle", side_effect=fake_load):
                results = load_mod.load_directory(directory, "http://fhir", workers=2)

            errors = [result for result in results if result.error]
            self.assertEqual(len(errors), 1)
            self.assertIn("HTTP 500", errors[0].error)
            self.assertEqual(len([r for r in results if not r.error]), 1)


if __name__ == "__main__":
    unittest.main()
