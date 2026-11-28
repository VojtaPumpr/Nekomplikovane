"""Build the few-shot index in IRIS on backend start, if it can and should.

Runs in the background from the backend container entrypoint (the API starts meanwhile;
analyses before the index is ready simply run without few-shot). Does nothing unless:

* ``STORAGE_BACKEND=iris`` (the vector index lives in IRIS – Vector Search),
* few-shot is enabled in ``backend/config.yaml``,
* ``sentence-transformers`` is installed (image built with ``FEWSHOT=1``),
* the index is empty or missing.

So it runs once per database; restarts and redeploys skip it. Manual equivalent:
``make index-train-docker`` / ``make index-train-iris``.
"""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "backend"), str(REPO / "src")]

from app.settings import _load_dotenv  # noqa: E402


def index_size() -> int:
    from storage.factory import make_vector_index

    try:
        return make_vector_index().count()
    except Exception:  # noqa: BLE001 - table not created yet
        return 0


def main() -> int:
    _load_dotenv()
    from cdc_harness.config import load_config

    if os.environ.get("STORAGE_BACKEND", "memory").lower() != "iris":
        return 0
    if not load_config().section("few_shot").get("enabled"):
        return 0
    if importlib.util.find_spec("sentence_transformers") is None:
        print("few-shot: image bez sentence-transformers (FEWSHOT=0) – analýzy poběží bez few-shot.", flush=True)
        return 0
    n = index_size()
    if n:
        print(f"few-shot: index v IRIS má {n} případů.", flush=True)
        return 0
    print("few-shot: index v IRIS je prázdný – plním z train splitu (jednou, může trvat desítky minut)…", flush=True)
    from cdc_harness.cli import main as cdc_main

    try:
        cdc_main(["index-train"])
    except BaseException as exc:  # noqa: BLE001 - never take the API down
        print(f"few-shot: plnění indexu selhalo ({type(exc).__name__}: {exc}) – zkus `make index-train-docker`.",
              flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
