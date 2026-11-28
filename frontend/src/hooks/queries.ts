import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { Complication, ComplicationsResponse, Grade, PatientSummary, ReasonCode, StatsQuery } from "@/core/api/types";
import { useApi } from "./api";

export const keys = {
  search: (q: string) => ["patients", "search", q] as const,
  favorites: ["favorites"] as const,
  patient: (id: string) => ["patient", id] as const,
  consents: (id: string) => ["consents", id] as const,
  encounters: (id: string) => ["encounters", id] as const,
  complications: (eid: string) => ["complications", eid] as const,
  timeline: (eid: string) => ["timeline", eid] as const,
  day: (eid: string, day: number) => ["day", eid, day] as const,
  operation: (eid: string) => ["operation", eid] as const,
  medication: (eid: string) => ["medication", eid] as const,
  dailyRecord: (eid: string) => ["daily-record", eid] as const,
  pancreasStats: (q: StatsQuery) => ["stats", "pancreas", q.group_by ?? "department", q.year_from ?? null, q.year_to ?? null] as const,
};

export function usePatientSearch(q: string) {
  const api = useApi();
  const term = q.trim();
  return useQuery({ queryKey: keys.search(term), queryFn: () => api.searchPatients(term), enabled: term.length >= 2 });
}

export function useFavorites(enabled: boolean) {
  const api = useApi();
  return useQuery({ queryKey: keys.favorites, queryFn: api.favorites, enabled });
}

/** Star toggle with optimistic update and rollback. */
export function useToggleFavorite() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ patient, add }: { patient: PatientSummary; add: boolean }) =>
      add ? api.addFavorite(patient.id) : api.removeFavorite(patient.id),
    onMutate: async ({ patient, add }) => {
      await qc.cancelQueries({ queryKey: keys.favorites });
      const prev = qc.getQueryData<PatientSummary[]>(keys.favorites);
      qc.setQueryData<PatientSummary[]>(keys.favorites, (old = []) =>
        add ? [...old.filter((p) => p.id !== patient.id), { ...patient, is_favorite: true }] : old.filter((p) => p.id !== patient.id),
      );
      return { prev };
    },
    onError: (_e, _v, ctx) => ctx?.prev && qc.setQueryData(keys.favorites, ctx.prev),
    onSettled: () => {
      // Only the favorites list changes; the star in search results is derived from it
      // (see Sidebar). Invalidating ["patients"] would re-run the open search and flicker.
      qc.invalidateQueries({ queryKey: keys.favorites });
    },
  });
}

export function usePatient(id: string | undefined) {
  const api = useApi();
  return useQuery({ queryKey: keys.patient(id ?? ""), queryFn: () => api.patient(id!), enabled: !!id });
}

export function useConsents(id: string, enabled: boolean) {
  const api = useApi();
  return useQuery({ queryKey: keys.consents(id), queryFn: () => api.consents(id), enabled });
}

export function useEncounters(id: string | undefined) {
  const api = useApi();
  return useQuery({ queryKey: keys.encounters(id ?? ""), queryFn: () => api.encounters(id!), enabled: !!id });
}

/** Complication table; polls while the analysis is queued/running. */
export function useComplications(eid: string | undefined) {
  const api = useApi();
  return useQuery({
    queryKey: keys.complications(eid ?? ""),
    queryFn: () => api.complications(eid!),
    enabled: !!eid,
    refetchInterval: (q) => {
      const st = q.state.data?.analysis.state;
      return st === "queued" || st === "running" ? 2000 : false;
    },
  });
}

export function useTimeline(eid: string | undefined) {
  const api = useApi();
  return useQuery({ queryKey: keys.timeline(eid ?? ""), queryFn: () => api.timeline(eid!), enabled: !!eid });
}

export function useDay(eid: string, day: number | null) {
  const api = useApi();
  return useQuery({ queryKey: keys.day(eid, day ?? 0), queryFn: () => api.day(eid, day!), enabled: day !== null });
}

export function useOperation(eid: string, enabled: boolean) {
  const api = useApi();
  return useQuery({ queryKey: keys.operation(eid), queryFn: () => api.operation(eid), enabled });
}

export function useMedication(eid: string | undefined) {
  const api = useApi();
  return useQuery({ queryKey: keys.medication(eid ?? ""), queryFn: () => api.medication(eid!), enabled: !!eid });
}

export type ReviewAction =
  | { kind: "confirm"; grade?: Grade }
  | { kind: "reject"; reason: ReasonCode; text?: string }
  | { kind: "regrade"; grade: Grade; reason: ReasonCode; text?: string }
  | { kind: "remove_citation"; citationId: string; text?: string }
  | { kind: "restore_citation"; citationId: string }
  | { kind: "undo" };

function optimistic(c: Complication, a: ReviewAction): Complication {
  switch (a.kind) {
    case "confirm": {
      const g = a.grade ?? c.grade_candidates[c.grade_candidates.length - 1];
      return { ...c, status: "confirmed", grade: g, grade_candidates: [g], certainty: "certain" };
    }
    case "regrade":
      return { ...c, status: "regraded", grade: a.grade, grade_candidates: [a.grade], certainty: "certain" };
    case "reject":
      return { ...c, status: "rejected" };
    case "remove_citation": {
      const q = [...c.complication_quotes, ...c.intervention_quotes].find((x) => x.citation_id === a.citationId);
      const keep = (qs: typeof c.complication_quotes) => qs.filter((x) => x.citation_id !== a.citationId);
      return { ...c, complication_quotes: keep(c.complication_quotes), intervention_quotes: keep(c.intervention_quotes),
        removed_quotes: q ? [...(c.removed_quotes ?? []), q] : c.removed_quotes };
    }
    case "restore_citation":
      return { ...c, removed_quotes: (c.removed_quotes ?? []).filter((x) => x.citation_id !== a.citationId) };
    default:
      return c;
  }
}

/** Physician review with optimistic update of the table and rollback on error. */
export function useReviewAction(eid: string) {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, action }: { id: string; action: ReviewAction }) => {
      switch (action.kind) {
        case "confirm":
          return api.confirm(id, action.grade);
        case "reject":
          return api.reject(id, action.reason, action.text);
        case "regrade":
          return api.regrade(id, action.grade, action.reason, action.text);
        case "remove_citation":
          return api.removeCitation(id, action.citationId, action.text);
        case "restore_citation":
          return api.restoreCitation(id, action.citationId);
        default:
          return api.undo(id);
      }
    },
    onMutate: async ({ id, action }) => {
      await qc.cancelQueries({ queryKey: keys.complications(eid) });
      const prev = qc.getQueryData<ComplicationsResponse>(keys.complications(eid));
      if (prev && action.kind !== "undo") {
        const all = [...prev.complications, ...prev.rejected].map((c) => (c.id === id ? optimistic(c, action) : c));
        qc.setQueryData<ComplicationsResponse>(keys.complications(eid), {
          ...prev,
          complications: all.filter((c) => c.status !== "rejected"),
          rejected: all.filter((c) => c.status === "rejected"),
        });
      }
      return { prev };
    },
    onError: (_e, _v, ctx) => ctx?.prev && qc.setQueryData(keys.complications(eid), ctx.prev),
    onSettled: () => {
      for (const k of [keys.complications(eid), keys.timeline(eid), ["day", eid], ["document"], ["patient"], ["encounters"]]) {
        qc.invalidateQueries({ queryKey: k });
      }
    },
  });
}

export function useStartAnalysis(eid: string) {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.startAnalysis(eid),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: keys.complications(eid) });
      qc.invalidateQueries({ queryKey: ["patient"] });
    },
  });
}

export function useImportFiles() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (files: File[]) => {
      const form = new FormData();
      for (const f of files) form.append("files", f, f.name);
      return api.importFiles(form);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["patients"] }),
  });
}


/** Indicator table VUK_CHI_003_21 for management (aggregated, no patient data). */
export function usePancreasStats(q: StatsQuery, enabled = true) {
  const api = useApi();
  return useQuery({ queryKey: keys.pancreasStats(q), queryFn: () => api.pancreasStats(q), enabled, placeholderData: (prev) => prev });
}


/** Today's record of the current hospitalization (draft / saved / yesterday's record). */
export function useDailyRecord(eid: string | undefined) {
  const api = useApi();
  return useQuery({ queryKey: keys.dailyRecord(eid ?? ""), queryFn: () => api.dailyRecord(eid!), enabled: !!eid });
}

/** Draft of today's record (autosave) – the same visit note the mobile app writes. */
export function useSaveDraft(eid: string) {
  const api = useApi();
  return useMutation({ mutationFn: ({ date, text }: { date: string; text: string }) => api.saveVisitNote(eid, date, text) });
}

/** Save today's record into the documentation: refreshes the record, timeline and day documents. */
export function useSaveDailyRecord(eid: string) {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ date, text }: { date: string; text: string }) => api.saveDailyRecord(eid, text, date),
    onSuccess: (data) => {
      qc.setQueryData(keys.dailyRecord(eid), data);
      qc.invalidateQueries({ queryKey: keys.timeline(eid) });
      qc.invalidateQueries({ queryKey: ["day", eid] });
      qc.invalidateQueries({ queryKey: keys.complications(eid) });
    },
  });
}
