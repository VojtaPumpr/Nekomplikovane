import type { Complication, ComplicationsResponse, TimelineDay } from "@/core/api/types";

export function comp(over: Partial<Complication> = {}): Complication {
  return {
    id: "an-1.C1",
    analysis_id: "an-1",
    day: 5,
    description: "nauzea",
    complication_quotes: [{ citation_id: "cit-1", text: "Od noci nauzea, 2x zvracela", document_id: "doc-1", document_type: "INP.Epikriza", day: 5, relative_time: "D+5 05:43", start: 10, end: 37 }],
    intervention_quotes: [{ citation_id: "cit-2", text: "opětovně zavedena NGS", document_id: "doc-1", document_type: "INP.Epikriza", day: 5, relative_time: "D+5 05:43", start: 39, end: 60 }],
    removed_quotes: [],
    ai_grade_candidates: ["I"],
    grade: "I",
    grade_candidates: ["I"],
    certainty: "certain",
    status: "ai_certain",
    support: 1,
    can_undo: false,
    confirmation_revoked: false,
    history: [],
    ...over,
  };
}

export function response(over: Partial<ComplicationsResponse> = {}): ComplicationsResponse {
  return {
    encounter_id: "enc-1",
    analysis: { state: "done", analysis_id: "an-1", job_id: null, error: null, created_at: null, model: null, prompt: null, grade: null, confidence_level: null, grade_candidates: [], warnings: [], warning_details: [] },
    overall_grade: { tone: "certain", grade: "I", suspected_grade: null },
    complications: [comp()],
    rejected: [],
    ...over,
  };
}

export function day(d: number, over: Partial<TimelineDay> = {}): TimelineDay {
  return {
    day: d, section: "hospital", document_types: ["Epikríza"], is_admission: false, is_operation: false, is_discharge: false,
    complication_tone: null, complication_ids: [], complication_quote: null, complication_course: false, summary: "Epikríza", summary_source: "documents", ...over,
  };
}
