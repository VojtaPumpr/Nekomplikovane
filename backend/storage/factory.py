"""Select storage implementations by ``STORAGE_BACKEND=memory|iris``."""

from __future__ import annotations

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent


def storage_backend() -> str:
    return os.environ.get("STORAGE_BACKEND", "memory").lower()


def data_dir() -> Path:
    return Path(os.environ.get("DATA_DIR", REPO_DIR / "data"))


def make_vector_index(persist: bool = True):
    if storage_backend() == "iris":
        from .iris.vector import IrisVectorIndex

        return IrisVectorIndex.from_env()
    from .memory.vector import InMemoryVectorIndex

    return InMemoryVectorIndex(data_dir() / "store" / "fewshot_index.json" if persist else None)
