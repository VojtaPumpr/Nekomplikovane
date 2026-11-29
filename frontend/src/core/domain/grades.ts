import type { Complication, OverallGrade, Quote } from "../api/types";

export const GRADES = ["I", "II", "IIIa", "IIIb", "IVa", "IVb", "V"] as const;
const ORDER: Record<string, number> = Object.fromEntries(GRADES.map((g, i) => [g, i]));

export function gradeRank(g: string | null | undefined): number {
  return g && g in ORDER ? ORDER[g] : -1;
}

export function maxGrade(grades: (string | null | undefined)[]): string | null {
  let best: string | null = null;
  for (const g of grades) if (g && gradeRank(g) > gradeRank(best)) best = g;
  return best;
}

export type RowTone = "certain" | "suspected";

/** Red for certain / confirmed / regraded, yellow for suspected (spec 5.1). */
export function complicationTone(c: Pick<Complication, "status" | "certainty">): RowTone {
  if (c.status === "confirmed" || c.status === "regraded" || c.status === "ai_certain") return "certain";
  return c.certainty === "certain" ? "certain" : "suspected";
}

/** Text of the Clavien–Dindo cell. */
export function gradeCellText(c: Pick<Complication, "status" | "grade" | "grade_candidates" | "certainty">): string {
  if (complicationTone(c) === "certain" && c.grade) return c.grade;
  return `susp. ${c.grade_candidates.join("/")}`;
}

export function isPhysicianConfirmed(c: Pick<Complication, "status">): boolean {
  return c.status === "confirmed" || c.status === "regraded";
}

/** Label of the overall grade badge in the patient header (spec 5.2). */
export function overallGradeLabel(o: OverallGrade): string {
  switch (o.tone) {
    case "certain":
      return `Clavien–Dindo: ${o.grade}`;
    case "suspected":
      return o.grade ? `Clavien–Dindo: ${o.grade}, suspektně ${o.suspected_grade}` : `Clavien–Dindo: suspektně ${o.suspected_grade}`;
    case "none":
      return "Bez komplikací";
    case "running":
      return "Analýza probíhá";
    case "pending_review":
      return "Čeká na kontrolu lékařem";
    default:
      return "Analýza nedostupná";
  }
}

/**
 * All citations of a complication – what happened and how it was treated – in one list:
 * the model often cites the same sentence as evidence and as the intervention. Duplicates
 * (same citation, or the same span of the same document) are shown once; order by day,
 * then by position in the source text.
 */
export function complicationQuotes(c: Pick<Complication, "complication_quotes" | "intervention_quotes">): Quote[] {
  const seen = new Set<string>();
  const out: Quote[] = [];
  for (const q of [...(c.complication_quotes ?? []), ...(c.intervention_quotes ?? [])]) {
    const span = `${q.document_id}:${q.start}:${q.end}`;
    if (seen.has(q.citation_id) || seen.has(span)) continue;
    seen.add(q.citation_id);
    seen.add(span);
    out.push(q);
  }
  return out
    .map((q, i) => ({ q, i }))
    .sort((a, b) => (a.q.day ?? Infinity) - (b.q.day ?? Infinity) || (a.q.document_id === b.q.document_id ? a.q.start - b.q.start : a.i - b.i))
    .map(({ q }) => q);
}

/** Citations of a complication grouped by day (oldest first) – one table row per day. */
export function complicationQuotesByDay(
  c: Pick<Complication, "day" | "complication_quotes" | "intervention_quotes">,
): { day: number; quotes: Quote[] }[] {
  const groups: { day: number; quotes: Quote[] }[] = [];
  for (const q of complicationQuotes(c)) {
    const day = q.day ?? c.day;
    const g = groups.find((x) => x.day === day);
    if (g) g.quotes.push(q);
    else groups.push({ day, quotes: [q] });
  }
  groups.sort((a, b) => a.day - b.day);
  return groups.length ? groups : [{ day: c.day, quotes: [] }];
}
