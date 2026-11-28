"""Seed demo data once, only when the application store is still empty.

Runs from the backend container entrypoint, so it must work for both storage backends:

* ``memory`` – full demo (users, fictional patients, analyses) as before,
* ``iris``   – only the demo accounts; patients and documents are the real ones
  already loaded into IRIS FHIR (``make load``).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "backend"), str(REPO / "src"), str(REPO / "scripts")]

from app.settings import _load_dotenv  # noqa: E402


def main() -> int:
    _load_dotenv()
    import seed_demo
    from app.container import Container

    c = Container()
    if c.app.list_users():
        print("App store už obsahuje data – demo seed se přeskakuje.")
        return 0

    if os.environ.get("STORAGE_BACKEND", "memory").lower() == "iris":
        seed_demo.seed_users(c)
        print(f"Seed hotov: {len(seed_demo.USERS)} demo uživatelů (pacienti se berou z IRIS FHIR).")
    else:
        seed_demo.seed(c)
        print("Seed hotov: demo pacienti, uživatelé a analýzy.")
    if hasattr(c.fhir, "flush"):
        c.fhir.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
