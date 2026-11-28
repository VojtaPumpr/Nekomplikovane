"""Management statistics: quality indicator VUK_CHI_003_21 (documentation/statistiky_vedeni.md)."""

from __future__ import annotations

import logging
import threading
import time

from .facts import CaseFacts, ComplicationLite, Exclusion, build_facts, first_hospitalizations, load_config
from .table import build_table

log = logging.getLogger(__name__)

__all__ = ["StatsService", "build_table", "build_facts", "CaseFacts", "ComplicationLite", "Exclusion", "load_config"]


class StatsService:
    """Collects :class:`CaseFacts` over all hospitalizations and builds the indicator table."""

    CACHE_TTL_SECONDS = 120.0

    def __init__(self, fhir, clinical, results, cfg: dict | None = None):
        self.fhir = fhir
        self.clinical = clinical
        self.results = results
        self.cfg = cfg or load_config()
        self._lock = threading.Lock()
        self._cache: tuple[float, list[CaseFacts], list[Exclusion]] | None = None

    def invalidate(self) -> None:
        with self._lock:
            self._cache = None

    def _complications(self, eid: str) -> list[ComplicationLite] | None:
        if self.results.analysis_info(eid).state != "done":
            return None
        active, _ = self.results.complications(eid, "doctor")
        return [
            ComplicationLite(grade=c.grade, certain=c.certainty == "certain", day=c.day, status=c.status)
            for c in active
        ]

    def collect(self) -> tuple[list[CaseFacts], list[Exclusion]]:
        with self._lock:
            if self._cache and time.monotonic() - self._cache[0] < self.CACHE_TTL_SECONDS:
                return self._cache[1], self._cache[2]
        facts: list[CaseFacts] = []
        excluded: list[Exclusion] = []
        for p in self.clinical.patients():
            for enc in self.clinical.encounters(p["id"]):
                eid = enc["id"]
                try:
                    case = self.clinical.case(eid)
                    if case is None:
                        continue
                    conditions = self.fhir.search("Condition", encounter=f"Encounter/{eid}")
                    procedures = self.fhir.search("Procedure", encounter=f"Encounter/{eid}")
                    out = build_facts(case, p, enc, conditions, procedures, self._complications(eid), self.cfg)
                except Exception:  # one broken case must not hide the whole table
                    log.exception("stats: cannot build facts for encounter %s", eid)
                    continue
                (excluded if isinstance(out, Exclusion) else facts).append(out)
        facts, readmissions = first_hospitalizations(facts)
        excluded += readmissions
        with self._lock:
            self._cache = (time.monotonic(), facts, excluded)
        return facts, excluded

    def table(self, group_by: str = "department", year_from: int | None = None, year_to: int | None = None) -> dict:
        facts, excluded = self.collect()
        return build_table(facts, self.cfg, group_by, year_from, year_to, excluded)
