from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("STORAGE_BACKEND", "memory")

BACKEND = Path(__file__).resolve().parent.parent
REPO = BACKEND.parent
FIXTURES = BACKEND / "tests" / "fixtures"
SYN1_XML = REPO / "dataset" / "synthetic" / "SYN-0001_documents_content.xml"


@pytest.fixture(scope="session")
def syn1_bundle():
    import json

    return json.loads((FIXTURES / "SYN-0001.bundle.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def syn1_case(syn1_bundle):
    from cdc_harness.case import case_from_bundle

    return case_from_bundle(syn1_bundle)


@pytest.fixture()
def test_cfg(tmp_path):
    from cdc_harness.config import load_config

    return load_config(
        overrides={
            "runs": {"n": 7, "workers": 1},
            "llm": {"log_dir": None},
            "embedding": {"provider": "fake", "dim": 64},
            "day_summary": {"enabled": True},
        }
    )


@pytest.fixture()
def fake_llm():
    from cdc_harness.llm_client import FakeLLMClient

    return FakeLLMClient(FIXTURES / "llm")
