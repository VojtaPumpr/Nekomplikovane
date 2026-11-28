from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts"))


@pytest.fixture(scope="module")
def container():
    from app.container import Container
    from app.settings import Settings
    from cdc_harness.config import load_config
    from storage.memory.app import InMemoryAppRepository
    from storage.memory.fhir import InMemoryFhirRepository
    from storage.memory.vector import InMemoryVectorIndex

    import seed_demo

    settings = Settings(llm_mode="fake", data_dir=Path(__import__("tempfile").mkdtemp()),
                        llm_fixtures=[REPO / "backend/tests/fixtures/llm", REPO / "backend/tests/fixtures/llm_demo"])
    cfg = load_config(overrides={"llm": {"log_dir": None}, "runs": {"workers": 1}})
    c = Container(settings, InMemoryFhirRepository(), InMemoryAppRepository(), InMemoryVectorIndex(), cfg)
    seed_demo.seed(c)
    return c


@pytest.fixture(scope="module")
def client(container):
    from app.main import create_app

    return TestClient(create_app(container))


def _login(client, login):
    r = client.post("/api/v1/auth/login", json={"login": login, "password": "demo"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="module")
def doctor(client):
    return _login(client, "lekar")


@pytest.fixture(scope="module")
def doctor2(client):
    return _login(client, "lekar2")


@pytest.fixture(scope="module")
def staff(client):
    return _login(client, "sestra")


@pytest.fixture(scope="module")
def patient(client):
    return _login(client, "pacient")


@pytest.fixture(scope="module")
def admin(client):
    return _login(client, "admin")


@pytest.fixture(scope="module")
def management(client):
    return _login(client, "vedeni")
