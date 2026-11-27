"""Every document text in all 500 cases survives XML -> FHIR -> case unchanged."""

from pathlib import Path

from cdc_harness.case import case_from_xml

REPO = Path(__file__).resolve().parents[3]


def test_all_cases_text_identical():
    from xml_parser.ingest import parse_patient_file

    files = sorted((REPO / "dataset" / "synthetic").glob("*.xml"))
    assert len(files) == 500
    for f in files:
        case = case_from_xml(f)
        raw = parse_patient_file(f, [])
        xml_texts = sorted(d.content for d in raw.operation.documents if d.content.strip() and d.typ != "RCP.Lek")
        assert xml_texts == sorted(d.content for d in case.documents if d.content.strip()), f.name
        assert case.op_start is not None and case.window_end is not None
