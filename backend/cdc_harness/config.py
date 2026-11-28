"""Configuration loading (``backend/config.yaml``)."""

from __future__ import annotations

import copy
import os
from pathlib import Path
from typing import Any

import yaml

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = BACKEND_DIR / "config.yaml"


class Config(dict):
    """Plain dict with attribute-free helpers; ``base_dir`` resolves relative paths."""

    base_dir: Path

    def path(self, value: str | Path) -> Path:
        p = Path(value)
        return p if p.is_absolute() else (self.base_dir / p).resolve()

    def section(self, name: str) -> dict[str, Any]:
        return self.get(name) or {}

    # --- resolved LLM settings (env overrides) ---
    @property
    def llm_model(self) -> str:
        llm = self.section("llm")
        return os.environ.get(llm.get("model_env", "LLM_MODEL")) or llm.get("model", "")

    @property
    def llm_server_type(self) -> str:
        llm = self.section("llm")
        return os.environ.get(llm.get("server_type_env", "LLM_SERVER_TYPE")) or llm.get("server_type", "openai")

    @property
    def llm_base_url(self) -> str:
        llm = self.section("llm")
        return os.environ.get(llm.get("base_url_env", "LLM_BASE_URL")) or llm.get("base_url", "")


def _deep_merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(path: str | Path | None = None, overrides: dict | None = None) -> Config:
    """Load the default config, optionally merged with another YAML file and overrides."""
    data = yaml.safe_load(DEFAULT_CONFIG.read_text(encoding="utf-8"))
    base_dir = DEFAULT_CONFIG.parent
    if path is not None and Path(path).resolve() != DEFAULT_CONFIG:
        extra = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        data = _deep_merge(data, extra)
    if overrides:
        data = _deep_merge(data, overrides)
    cfg = Config(data)
    cfg.base_dir = base_dir
    return cfg
