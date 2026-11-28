"""Step 4 – deterministic Clavien–Dindo rules (tech. spec chap. 8, ``rules/cdc_v1.yaml``)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from ..models import GRADE_ORDER, GRADES

WARN_ANESTHESIA_UNKNOWN = "ANESTHESIA_UNKNOWN"
WARN_ORGAN_COUNT_UNKNOWN = "ORGAN_COUNT_UNKNOWN"
WARN_ICU_WITHOUT_ORGAN = "ICU_WITHOUT_ORGAN_DYSFUNCTION"


def sort_grades(grades) -> list[str]:
    return sorted(set(grades), key=lambda g: GRADE_ORDER[g])


@dataclass(slots=True)
class GradedTreatment:
    type: str
    anesthesia: str
    candidates: list[str]
    flags: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ComplicationGrade:
    candidates: list[str]
    flags: list[str]  # warning codes raised by rules


class CdcRules:
    def __init__(self, data: dict):
        self.data = data
        self.version = data.get("version", "cdc")
        self.interventions = set(data.get("interventions", []))

    @classmethod
    def load(cls, path: str | Path) -> "CdcRules":
        return cls(yaml.safe_load(Path(path).read_text(encoding="utf-8")))

    def grade_treatment(self, ttype: str, anesthesia: str, organ_count: int | None) -> GradedTreatment:
        d = self.data
        flags: list[str] = []
        if ttype == "death":
            cands = d["death"]
        elif ttype == "icu_management":
            icu = d["icu"]
            if icu.get("require_organ_dysfunction") and (organ_count is None or organ_count < 1):
                cands = []  # monitoring without organ dysfunction: does not raise the grade
                flags.append(WARN_ICU_WITHOUT_ORGAN)
            elif organ_count is None:
                cands = icu["organ_count_unknown"]
                flags.append(WARN_ORGAN_COUNT_UNKNOWN)
            elif organ_count >= 2:
                cands = icu["organ_count_2_plus"]
            elif organ_count == 1:
                cands = icu["organ_count_1"]
            else:
                cands = icu["organ_count_0"]
        elif ttype in self.interventions:
            if anesthesia == "unknown":
                flags.append(WARN_ANESTHESIA_UNKNOWN)
                cands = (d.get("anesthesia_unknown_overrides") or {}).get(ttype) or d["intervention_by_anesthesia"]["unknown"]
            else:
                cands = d["intervention_by_anesthesia"].get(anesthesia, d["intervention_by_anesthesia"]["unknown"])
        else:
            cands = d["treatment_grades"].get(ttype, ["I"])
        return GradedTreatment(ttype, anesthesia, sort_grades(cands), flags)

    def grade_complication(
        self, treatments: list[tuple[str, str]], organ_count: int | None, death: bool, icu_admitted: bool
    ) -> ComplicationGrade:
        """Grade = highest grade over (verified) treatments. Returns a candidate SET.

        ``treatments`` are ``(type, anesthesia)`` pairs of verified treatments only.
        Death and unplanned ICU flags count even when the LLM did not add a matching
        treatment, provided the complication itself is verified.
        """
        graded = [self.grade_treatment(t, a, organ_count) for t, a in treatments]
        types = {t for t, _ in treatments}
        if death and "death" not in types:
            graded.append(self.grade_treatment("death", "not_applicable", organ_count))
        if icu_admitted and "icu_management" not in types:
            graded.append(self.grade_treatment("icu_management", "not_applicable", organ_count))
        flags = sorted({f for g in graded for f in g.flags})
        cands = max_of_sets([g.candidates for g in graded])
        if not cands:  # no treatment, or only treatments that do not grade (ICU monitoring in v2)
            cands = sort_grades(self.data.get("no_treatment", ["I"]))
        return ComplicationGrade(cands, flags)


def max_of_sets(sets: list[list[str]]) -> list[str]:
    """Possible maxima over several candidate sets (tech. spec 8.2).

    v is achievable iff v belongs to some set and v >= min of every set.
    Example: {II} and {IIIa, IIIb} -> {IIIa, IIIb}.
    """
    sets = [s for s in sets if s]
    if not sets:
        return []
    floor = max(min(GRADE_ORDER[g] for g in s) for s in sets)
    return sort_grades(g for s in sets for g in s if GRADE_ORDER[g] >= floor)


def patient_candidates(complication_sets: list[list[str]]) -> list[str]:
    """Candidates of the patient grade; ``["none"]`` without complications."""
    cands = max_of_sets(complication_sets)
    return cands or ["none"]


def grade_rank(grade: str) -> int:
    """Ordinal rank incl. ``none`` (-1); unknown values rank lowest."""
    if grade == "none":
        return -1
    return GRADE_ORDER.get(grade, -2)


__all__ = ["CdcRules", "max_of_sets", "patient_candidates", "sort_grades", "grade_rank", "GRADES"]
