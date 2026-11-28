"""Select storage implementations by ``STORAGE_BACKEND=memory|iris``."""

from __future__ import annotations

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent


def storage_backend() -> str:
    return os.environ.get("STORAGE_BACKEND", "memory").lower()


def data_dir() -> Path:
    """DATA_DIR; a relative path is resolved against the repository root (not the cwd),
    so the seed script (run from the root) and the backend (run from backend/) agree."""
    p = Path(os.environ.get("DATA_DIR") or REPO_DIR / "data")
    return p if p.is_absolute() else (REPO_DIR / p).resolve()


def persist_enabled() -> bool:
    return os.environ.get("STORE_PERSIST", "1") not in ("0", "false", "no")


def make_vector_index(persist: bool = True):
    if storage_backend() == "iris":
        from .iris.vector import IrisVectorIndex

        return IrisVectorIndex.from_env()
    from .memory.vector import InMemoryVectorIndex

    return InMemoryVectorIndex(data_dir() / "store" / "fewshot_index.json" if persist and persist_enabled() else None)


def make_fhir_repository():
    if storage_backend() == "iris":
        from .iris.fhir import IrisFhirRepository

        return IrisFhirRepository.from_env()
    from .memory.fhir import InMemoryFhirRepository

    return InMemoryFhirRepository(data_dir() / "store" / "fhir.json" if persist_enabled() else None)


def make_app_repository():
    if storage_backend() == "iris":
        from .iris.app import IrisAppRepository

        return IrisAppRepository()
    from .memory.app import InMemoryAppRepository

    return InMemoryAppRepository(data_dir() / "store" / "app.json" if persist_enabled() else None)
