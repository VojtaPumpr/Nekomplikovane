"""Application settings from environment (``.env``; see ``.env.example``)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from storage.factory import data_dir

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent


def _load_dotenv() -> None:
    env = REPO_DIR / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


@dataclass
class Settings:
    jwt_secret: str = "dev-only-secret-change-me-in-env-0123456789"
    jwt_ttl_minutes: int = 12 * 60
    storage_backend: str = "memory"
    data_dir: Path = REPO_DIR / "data"
    llm_mode: str = "auto"  # real | fake | auto (real when LLM_API_KEY is set)
    llm_fixtures: list[Path] = field(default_factory=list)
    analysis_workers: int = 2
    analysis_mode: str = "full"
    cors_origins: list[str] = field(default_factory=lambda: ["*"])
    undo_window_minutes: int = 10

    @classmethod
    def from_env(cls) -> "Settings":
        _load_dotenv()
        fixtures = os.environ.get("LLM_FIXTURES")
        fixture_dirs = (
            [Path(p) for p in fixtures.split(os.pathsep) if p]
            if fixtures
            else [
                # Split-specific fixtures must win over the legacy demo dirs,
                # otherwise old llm/llm_demo responses shadow llm_train/llm_test.
                BACKEND_DIR / "tests" / "fixtures" / "llm_train",
                BACKEND_DIR / "tests" / "fixtures" / "llm_test",
                BACKEND_DIR / "tests" / "fixtures" / "llm",
                BACKEND_DIR / "tests" / "fixtures" / "llm_demo",
            ]
        )
        return cls(
            jwt_secret=os.environ.get("JWT_SECRET") or cls.jwt_secret,
            storage_backend=os.environ.get("STORAGE_BACKEND", "memory"),
            data_dir=data_dir(),
            llm_mode=os.environ.get("LLM_MODE", "auto"),
            llm_fixtures=fixture_dirs,
            analysis_workers=int(os.environ.get("ANALYSIS_WORKERS", "2")),
            analysis_mode=os.environ.get("ANALYSIS_MODE", "full"),
            cors_origins=[o.strip() for o in os.environ.get("CORS_ORIGINS", "*").split(",")],
        )
