"""ATC -> monitored medication category (deterministic, overrides the LLM guess)."""

from __future__ import annotations

CATEGORY_ORDER = ["chemotherapy", "antibiotic", "antiplatelet", "anticoagulant", "thrombolytic", "analgesic", "other"]
MONITORED = set(CATEGORY_ORDER) - {"other"}

_PREFIXES: list[tuple[str, str]] = [
    ("L01", "chemotherapy"),
    ("J01", "antibiotic"),
    ("B01AC", "antiplatelet"),
    ("B01AA", "anticoagulant"),
    ("B01AB", "anticoagulant"),
    ("B01AE", "anticoagulant"),
    ("B01AF", "anticoagulant"),
    ("B01AD", "thrombolytic"),
    ("N02", "analgesic"),
]


def category_from_atc(atc: str | None) -> str | None:
    if not atc:
        return None
    code = atc.strip().upper()
    for prefix, cat in _PREFIXES:
        if code.startswith(prefix):
            return cat
    return "other"
