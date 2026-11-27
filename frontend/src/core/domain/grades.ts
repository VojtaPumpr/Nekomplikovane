import type { Complication, OverallGrade } from "../api/types";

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
  return `Suspektní komplikace (${c.grade_candidates.join("/")})`;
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
