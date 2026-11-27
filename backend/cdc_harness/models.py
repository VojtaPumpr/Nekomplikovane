"""Pydantic models: LLM output schemas (validated) and the analysis result (API/JSON)."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

GRADES = ["I", "II", "IIIa", "IIIb", "IVa", "IVb", "V"]
GRADE_ORDER = {g: i for i, g in enumerate(GRADES)}
PATIENT_GRADES = ["none", *GRADES]  # "none" = no complication

TreatmentType = Literal[
    "observation_only",
    "grade1_drug",
    "physiotherapy",
    "bedside_wound_opening",
    "bedside_procedure",
    "other_drug",
    "transfusion",
    "parenteral_nutrition",
    "intervention_endoscopic",
    "intervention_radiological",
    "intervention_surgical",
    "icu_management",
    "death",
]
Anesthesia = Literal["general", "local", "none", "unknown", "not_applicable"]


def _coerce_day(value):
    """Accept 5, "5", "D+5", "D5", "D-2"."""
    if isinstance(value, str):
        m = re.search(r"([+-]?\d+)", value.replace(" ", ""))
        if m:
            return int(m.group(1))
    return value


class _Lenient(BaseModel):
    model_config = ConfigDict(extra="ignore")


# ---------------------------------------------------------------- extraction


class QuoteRef(_Lenient):
    segment_id: str
    quote: str


class ExtractedTreatment(_Lenient):
    type: TreatmentType
    detail: str = ""
    anesthesia: Anesthesia = "not_applicable"
    segment_id: str
    quote: str


class IcuInfo(_Lenient):
    admitted: bool = False
    planned: bool = False


class OrganDysfunction(_Lenient):
    count: int | None = Field(default=None, description="null = unknown")
    organs: list[str] = Field(default_factory=list)
    evidence: list[QuoteRef] = Field(default_factory=list)


class ExtractedComplication(_Lenient):
    id: str = ""
    description: str
    onset_day: int
    evidence: list[QuoteRef] = Field(min_length=1)
    treatments: list[ExtractedTreatment] = Field(default_factory=list)
    icu: IcuInfo = Field(default_factory=IcuInfo)
    organ_dysfunction: OrganDysfunction = Field(default_factory=OrganDysfunction)
    death: bool = False

    _day = field_validator("onset_day", mode="before")(_coerce_day)


class IntraoperativeEvent(_Lenient):
    description: str
    segment_id: str
    quote: str


class Intraoperative(_Lenient):
    no_complications_stated: QuoteRef | None = None
    events: list[IntraoperativeEvent] = Field(default_factory=list)


class ExtractionOutput(_Lenient):
    complications: list[ExtractedComplication] = Field(default_factory=list)
    intraoperative: Intraoperative = Field(default_factory=Intraoperative)


# ---------------------------------------------------------------- medication

MedPhase = Literal["preoperative", "perioperative", "postoperative", "discharge"]
MedCategory = Literal[
    "chemotherapy", "antibiotic", "antiplatelet", "anticoagulant", "thrombolytic", "analgesic", "other"
]


class ExtractedMedication(_Lenient):
    name: str
    dose: str = ""
    phase: MedPhase
    category: MedCategory = "other"
    atc_guess: str | None = None
    segment_id: str
    quote: str


class ExtractedAllergy(_Lenient):
    substance: str
    reaction: str = ""
    segment_id: str
    quote: str


class ExtractedAdverseEffect(_Lenient):
    drug: str
    effect: str
    segment_id: str
    quote: str


class MedicationOutput(_Lenient):
    medications: list[ExtractedMedication] = Field(default_factory=list)
    allergies: list[ExtractedAllergy] = Field(default_factory=list)
    adverse_effects: list[ExtractedAdverseEffect] = Field(default_factory=list)


# ---------------------------------------------------------------- baseline / summary


class BaselineOutput(_Lenient):
    grade: str
    rationale: str = ""


class DaySummaryItem(_Lenient):
    day: int
    summary: str

    _day = field_validator("day", mode="before")(_coerce_day)


class DaySummaryOutput(_Lenient):
    days: list[DaySummaryItem] = Field(default_factory=list)


# ---------------------------------------------------------------- result (chap. 10.1 + 6.7)


class Citation(BaseModel):
    id: str
    document_reference_id: str
    document_type: str
    relative_time: str | None
    day: int | None
    segment_id: str
    start: int
    end: int
    quote: str
    match: Literal["exact", "normalized", "fuzzy"]


class CitedText(BaseModel):
    citation_id: str
    text: str


class TreatmentResult(BaseModel):
    type: str
    detail: str = ""
    anesthesia: str = "not_applicable"
    citation_ids: list[str] = Field(default_factory=list)
    verified: bool = True


class ComplicationResult(BaseModel):
    id: str
    description: str
    onset_day: int
    grade_candidates: list[str]
    certainty: Literal["certain", "suspected"] = "suspected"
    support: float = 0.0
    status: Literal["ai_certain", "ai_suspected", "confirmed", "rejected", "regraded"] = "ai_suspected"
    complication_quotes: list[CitedText] = Field(default_factory=list)
    intervention_quotes: list[CitedText] = Field(default_factory=list)
    treatments: list[TreatmentResult] = Field(default_factory=list)
    citation_ids: list[str] = Field(default_factory=list)
    icu: IcuInfo = Field(default_factory=IcuInfo)
    organ_count: int | None = None
    organs: list[str] = Field(default_factory=list)
    death: bool = False
    runs: list[int] = Field(default_factory=list)


class AnalysisWarning(BaseModel):
    code: str
    severity: Literal["info", "warning", "critical"]
    message: str
    related: list[str] = Field(default_factory=list)


class Confidence(BaseModel):
    score: float
    level: Literal["high", "medium", "low"]
    agreement: float
    runs_valid: int
    runs_total: int


class VersionInfo(BaseModel):
    harness: str
    model: str
    prompt: str
    rules: str
    embedding: str | None
    few_shot: bool
    n_runs: int
    medication_prompt: str | None = None


class IntraoperativeEventResult(BaseModel):
    description: str
    citation_id: str
    text: str


class IntraoperativeResult(BaseModel):
    no_complications_stated: CitedText | None = None
    events: list[IntraoperativeEventResult] = Field(default_factory=list)


class MedicationItem(BaseModel):
    id: str
    name: str
    dose: str = ""
    phase: str
    category: str
    atc: str | None = None
    atc_is_guess: bool = False
    source: Literal["eRecept", "text"]
    citation_id: str | None = None
    day: int | None = None


class AllergyItem(BaseModel):
    substance: str
    reaction: str = ""
    citation_id: str


class AdverseEffectItem(BaseModel):
    drug: str
    effect: str
    citation_id: str


class MedicationResult(BaseModel):
    items: list[MedicationItem] = Field(default_factory=list)
    allergies: list[AllergyItem] = Field(default_factory=list)
    adverse_effects: list[AdverseEffectItem] = Field(default_factory=list)


class DaySummary(BaseModel):
    day: int
    summary: str
    source: Literal["ai", "p1"] = "ai"


class RunSummary(BaseModel):
    run: int
    valid: bool
    candidates: list[str] = Field(default_factory=list)
    n_complications: int = 0
    error: str | None = None


class Usage(BaseModel):
    calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_s: float = 0.0


class AnalysisResult(BaseModel):
    analysis_id: str
    case_id: str
    encounter_id: str
    patient_id: str
    status: Literal["preliminary", "final", "amended"] = "preliminary"
    grade: str  # none | I..V | not_assigned
    candidates: list[str]
    confidence: Confidence
    complications: list[ComplicationResult] = Field(default_factory=list)
    low_support: list[ComplicationResult] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    warnings: list[AnalysisWarning] = Field(default_factory=list)
    intraoperative: IntraoperativeResult = Field(default_factory=IntraoperativeResult)
    medication: MedicationResult | None = None
    day_summaries: list[DaySummary] = Field(default_factory=list)
    runs: list[RunSummary] = Field(default_factory=list)
    few_shot_cases: list[str] = Field(default_factory=list)
    version: VersionInfo
    usage: Usage = Field(default_factory=Usage)
    created_at: str
    review: dict | None = None

    def citation(self, cid: str) -> Citation | None:
        return next((c for c in self.citations if c.id == cid), None)
