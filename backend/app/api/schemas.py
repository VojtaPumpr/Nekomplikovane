"""API schemas (OpenAPI -> TypeScript types for the frontend via openapi-typescript)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel as _PydanticBase
from pydantic import ConfigDict, Field


class BaseModel(_PydanticBase):
    """Fields with defaults are still REQUIRED in response schemas (precise TS types)."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

Role = Literal["doctor", "staff", "patient", "admin", "management"]
Tone = Literal["certain", "suspected", "none", "unavailable", "running", "pending_review"]
ComplicationStatus = Literal["ai_certain", "ai_suspected", "confirmed", "rejected", "regraded"]
ReasonCode = Literal["not_a_complication", "planned_care", "wrong_day", "wrong_severity", "missed_information", "other"]
AnalysisState = Literal["none", "queued", "running", "done", "failed"]


class LoginRequest(BaseModel):
    login: str
    password: str


class Me(BaseModel):
    id: str
    login: str
    display_name: str
    role: Role
    patient_id: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: Me


class OverallGrade(BaseModel):
    tone: Tone
    grade: str | None = Field(None, description="highest grade over non-rejected complications")
    suspected_grade: str | None = Field(None, description="higher grade that is only suspected")


class PatientSummary(BaseModel):
    id: str
    name: str
    birth_date: str | None = None
    rc: str | None = None
    case_ids: list[str] = Field(default_factory=list)
    is_favorite: bool = False
    room: str | None = Field(None, description="ward/room parsed from the newest Epikríza")
    ward: str | None = Field(None, description="normalized ward: JIP / ARO / ORIM / standardní oddělení")
    room_number: str | None = Field(None, description="room number if present in Pobyt")


class Allergy(BaseModel):
    text: str
    source: Literal["record", "analysis"]


class PatientDetail(BaseModel):
    id: str
    name: str
    birth_date: str | None = None
    death_date: str | None = None
    age: int | None = None
    gender: Literal["male", "female", "other", "unknown"] = "unknown"
    rc: str | None = None
    phone: str | None = None
    case_ids: list[str] = Field(default_factory=list)
    is_favorite: bool = False
    admission_reason: str | None = None
    current_encounter_id: str | None = None
    room: str | None = Field(None, description="ward/room parsed from the newest Epikríza")
    ward: str | None = Field(None, description="normalized ward: JIP / ARO / ORIM / standardní oddělení")
    room_number: str | None = Field(None, description="room number if present in Pobyt")
    latest_plan: str | None = Field(None, description="plan parsed from the newest Epikríza")
    latest_epikriza_day: int | None = None
    overall_grade: OverallGrade
    allergies: list[Allergy] = Field(default_factory=list)


class ConsentItem(BaseModel):
    id: str
    title: str
    date: str | None = None
    status: str


class VisitNote(BaseModel):
    encounter_id: str
    date: str
    text: str = ""
    updated_at: str | None = None
    updated_by: str | None = None


class VisitNoteRequest(BaseModel):
    date: str
    text: str


class PreviousRecord(BaseModel):
    text: str
    day: int
    date: str | None = None
    document_id: str
    written_in_app: bool = False


class SavedRecord(BaseModel):
    document_id: str
    text: str
    saved_at: str | None = Field(None, description="real time of saving (UTC); the document date is the record day")
    saved_by: str | None = None
    version: str | None = None


class DailyRecord(BaseModel):
    """Today's record (epikríza) of a hospitalization: draft, saved document and yesterday's record."""

    encounter_id: str
    date: str = Field(description="day of the record, ISO YYYY-MM-DD")
    day: int = Field(description="day relative to the operation (D+N)")
    simulated: bool = Field(False, description="finished hospitalization (demo data): 'today' = day after the last epicrisis")
    text: str = Field("", description="latest draft, otherwise the saved record")
    draft_updated_at: str | None = None
    draft_updated_by: str | None = None
    saved: SavedRecord | None = None
    saved_differs: bool = Field(False, description="the draft was edited after saving into the documentation")
    previous: PreviousRecord | None = Field(None, description="yesterday's record: the latest epicrisis before this day")
    analysis_outdated: bool = Field(False, description="the record was saved after the last complication analysis")


class DailyRecordRequest(BaseModel):
    date: str | None = Field(None, description="YYYY-MM-DD; default = clinical today of the hospitalization")
    text: str = Field(min_length=1, max_length=50_000)


class EncounterSummary(BaseModel):
    id: str
    case_id: str
    period_start: str | None = None
    period_end: str | None = None
    reason: str | None = None
    operation_name: str | None = None
    is_current: bool = False
    overall_grade: OverallGrade
    analysis_state: AnalysisState = "none"
    op_date: str | None = Field(None, description="calendar date of D+0 (operation day), ISO YYYY-MM-DD")


class Quote(BaseModel):
    citation_id: str
    text: str
    document_id: str
    document_type: str
    day: int | None = None
    relative_time: str | None = None
    start: int
    end: int


class HistoryEntry(BaseModel):
    at: str
    actor: str
    action: Literal["ai_proposal", "confirm", "reject", "regrade", "undo", "remove_citation", "restore_citation"]
    grade: str | None = None
    reason_code: str | None = None
    reason_text: str | None = None
    detail: str | None = None


class Complication(BaseModel):
    id: str
    analysis_id: str
    day: int
    description: str
    complication_quotes: list[Quote] = Field(default_factory=list)
    intervention_quotes: list[Quote] = Field(default_factory=list)
    removed_quotes: list[Quote] = Field(
        default_factory=list, description="AI citations the physician removed as irrelevant (kept for audit / restore)"
    )
    ai_grade_candidates: list[str]
    grade: str | None = Field(None, description="current single grade (confirmed/regraded/certain)")
    grade_candidates: list[str]
    certainty: Literal["certain", "suspected"]
    status: ComplicationStatus
    support: float
    can_undo: bool = False
    history: list[HistoryEntry] = Field(default_factory=list)
    #: the physician confirmed it, then citations were removed/restored -> must be confirmed again
    confirmation_revoked: bool = False



class AnalysisWarningInfo(BaseModel):
    code: str
    severity: Literal["info", "warning", "critical"]
    message: str


class AnalysisInfo(BaseModel):
    state: AnalysisState
    analysis_id: str | None = None
    job_id: str | None = None
    error: str | None = None
    created_at: str | None = None
    model: str | None = None
    prompt: str | None = None
    grade: str | None = None
    confidence_level: str | None = None
    grade_candidates: list[str] = Field(
        default_factory=list, description="possible grades when the grade is not assigned (abstention)"
    )
    warnings: list[str] = Field(default_factory=list, description="warning codes")
    warning_details: list[AnalysisWarningInfo] = Field(default_factory=list)


class ComplicationsResponse(BaseModel):
    encounter_id: str
    analysis: AnalysisInfo
    overall_grade: OverallGrade
    complications: list[Complication]
    rejected: list[Complication] = Field(default_factory=list)


class TimelineDay(BaseModel):
    day: int
    section: Literal["before_admission", "hospital", "after_discharge"]
    document_types: list[str]
    is_admission: bool = False
    is_operation: bool = False
    is_discharge: bool = False
    complication_tone: Literal["certain", "suspected"] | None = None
    complication_ids: list[str] = Field(default_factory=list)
    complication_quote: str | None = None
    #: a later day of a complication that started earlier (a citation of it on this day)
    complication_course: bool = False
    summary: str | None = None
    summary_source: Literal["ai", "documents"] = "documents"


class TimelineResponse(BaseModel):
    encounter_id: str
    admission_day: int | None
    operation_day: int | None
    discharge_day: int | None
    period_start: str | None = None
    period_end: str | None = None
    days: list[TimelineDay]
    op_date: str | None = Field(None, description="calendar date of D+0 (operation day), ISO YYYY-MM-DD")


class Highlight(BaseModel):
    start: int
    end: int
    kind: Literal["complication", "intervention", "intraoperative"]
    tone: Literal["certain", "suspected", "info"]
    citation_id: str
    complication_id: str | None = None


class DocumentView(BaseModel):
    id: str
    encounter_id: str
    document_type: str
    document_type_label: str
    relative_time: str | None
    day: int | None
    text: str
    note: str | None = None
    metadata: dict[str, str] = Field(default_factory=dict)
    highlights: list[Highlight] = Field(default_factory=list)


class DayDetail(BaseModel):
    encounter_id: str
    day: int
    documents: list[DocumentView]
    complications: list[Complication] = Field(default_factory=list)


class IntraoperativeEvent(BaseModel):
    description: str
    quote: Quote


class OperationView(BaseModel):
    encounter_id: str
    operation_name: str | None
    day: int | None
    protocols: list[DocumentView]
    no_complications_stated: Quote | None = None
    events: list[IntraoperativeEvent] = Field(default_factory=list)
    analysis_state: AnalysisState


class MedicationEntry(BaseModel):
    id: str
    name: str
    dose: str = ""
    phase: Literal["preoperative", "perioperative", "postoperative", "discharge"]
    category: Literal["chemotherapy", "antibiotic", "antiplatelet", "anticoagulant", "thrombolytic", "analgesic", "other"]
    atc: str | None = None
    atc_is_guess: bool = False
    source: Literal["eRecept", "text"]
    day: int | None = None
    quote: Quote | None = None


class AllergyEntry(BaseModel):
    substance: str
    reaction: str = ""
    quote: Quote | None = None


class AdverseEffectEntry(BaseModel):
    drug: str
    effect: str
    quote: Quote | None = None


class MedicationResponse(BaseModel):
    encounter_id: str
    analysis_state: AnalysisState
    items: list[MedicationEntry]
    allergies: list[AllergyEntry]
    adverse_effects: list[AdverseEffectEntry]
    op_date: str | None = Field(None, description="calendar date of D+0 (operation day), ISO YYYY-MM-DD")


class ConfirmRequest(BaseModel):
    grade: str | None = Field(None, description="required when the AI proposed several candidate grades")


class RejectRequest(BaseModel):
    reason_code: ReasonCode
    reason_text: str | None = None


class CitationReviewRequest(BaseModel):
    reason_text: str | None = Field(None, description="optional note why the citation is not relevant")


class RegradeRequest(BaseModel):
    grade: Literal["I", "II", "IIIa", "IIIb", "IVa", "IVb", "V"]
    reason_code: ReasonCode
    reason_text: str | None = None


class AnalysisRequest(BaseModel):
    mode: Literal["full", "fast"] | None = None


class AnalysisJob(BaseModel):
    id: str
    encounter_id: str
    status: Literal["queued", "running", "done", "failed"]
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None
    error: str | None = None
    result_ref: str | None = None


class ImportRecord(BaseModel):
    id: str
    filename: str
    status: Literal["queued", "running", "done", "failed"]
    error: str | None = None
    created_at: str
    encounter_ids: list[str] = Field(default_factory=list)
    job_ids: list[str] = Field(default_factory=list)


class ImportResponse(BaseModel):
    imports: list[ImportRecord]


# ---------------------------------------------------------------- management statistics


class StatsCell(BaseModel):
    text: str = Field(description="formatted exactly like the KZP portal (Czech decimal comma)")
    value: float | None = None
    count: int | None = None
    signal: Literal["red", "orange", "green"] | None = None
    note: str | None = None


class StatsRow(BaseModel):
    label: str
    kind: Literal["reference", "group", "subgroup", "total"]
    n: int
    cells: dict[str, StatsCell]
    children: list["StatsRow"] = Field(default_factory=list, description="drill-down: operating surgeons of a department")


class StatsColumn(BaseModel):
    key: str
    label: str
    group: str


class StatsPeriod(BaseModel):
    year_from: int | None = None
    year_to: int | None = None
    available_years: list[int] = Field(default_factory=list)


class StatsLegendItem(BaseModel):
    abbr: str
    text: str


class CdcDistribution(BaseModel):
    label: str
    n: int
    counts: dict[str, int]
    pending_review: int
    not_analysed: int


class StatsModelInfo(BaseModel):
    fitted: bool
    deaths_90: int
    deaths_hospital: int
    alpha_90: float
    alpha_hospital: float


class IndicatorTable(BaseModel):
    indicator_code: str
    indicator_title: str
    source_url: str
    title: str
    group_by: Literal["department", "operation", "operator"]
    period: StatsPeriod
    columns: list[StatsColumn]
    reference: StatsRow
    rows: list[StatsRow]
    total: StatsRow
    notes: list[str]
    legend: list[StatsLegendItem]
    cdc_distribution: list[CdcDistribution]
    model: StatsModelInfo
