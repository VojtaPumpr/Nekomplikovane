import type { components } from "./schema";

type S = components["schemas"];

export type Me = S["Me"];
export type Role = Me["role"];
export type TokenResponse = S["TokenResponse"];
export type PatientSummary = S["PatientSummary"];
export type PatientDetail = S["PatientDetail"];
export type OverallGrade = S["OverallGrade"];
export type ConsentItem = S["ConsentItem"];
export type EncounterSummary = S["EncounterSummary"];
export type Complication = S["Complication"];
export type ComplicationsResponse = S["ComplicationsResponse"];
export type AnalysisInfo = S["AnalysisInfo"];
export type HistoryEntry = S["HistoryEntry"];
export type Quote = S["Quote"];
export type TimelineResponse = S["TimelineResponse"];
export type TimelineDay = S["TimelineDay"];
export type DayDetail = S["DayDetail"];
export type DocumentView = S["DocumentView"];
export type Highlight = S["Highlight"];
export type OperationView = S["OperationView"];
export type MedicationResponse = S["MedicationResponse"];
export type MedicationEntry = S["MedicationEntry"];
export type AnalysisJob = S["AnalysisJob"];
export type ImportRecord = S["ImportRecord"];
export type RejectRequest = S["RejectRequest"];
export type RegradeRequest = S["RegradeRequest"];
export type ReasonCode = RejectRequest["reason_code"];
export type Grade = RegradeRequest["grade"];
export type MedicationPhase = MedicationEntry["phase"];
export type MedicationCategory = MedicationEntry["category"];
export type IndicatorTable = S["IndicatorTable"];
export type StatsRow = S["StatsRow"];
export type StatsCell = S["StatsCell"];
export type StatsColumn = S["StatsColumn"];
export type CdcDistribution = S["CdcDistribution"];
export type StatsGroupBy = IndicatorTable["group_by"];
export type StatsSignal = NonNullable<StatsCell["signal"]>;

export interface StatsQuery {
  group_by?: StatsGroupBy;
  year_from?: number | null;
  year_to?: number | null;
}
export type DailyRecord = S["DailyRecord"];
export type VisitNote = S["VisitNote"];
