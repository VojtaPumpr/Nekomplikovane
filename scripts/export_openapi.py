"""Write the backend OpenAPI schema to frontend/openapi.json (input for openapi-typescript)."""

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "backend"), str(REPO / "src")]

from app.container import Container  # noqa: E402
from app.main import create_app  # noqa: E402
from app.settings import Settings  # noqa: E402
from storage.memory.app import InMemoryAppRepository  # noqa: E402
from storage.memory.fhir import InMemoryFhirRepository  # noqa: E402

app = create_app(Container(Settings(), InMemoryFhirRepository(), InMemoryAppRepository(), vector=object()))
out = REPO / "frontend" / "openapi.json"
out.write_text(json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"OpenAPI -> {out}")
