import type { AnalysisInfo } from "../api/types";

/** The model did not assign a grade (abstention → the case goes to the doctor). */
export function isAbstention(a: Pick<AnalysisInfo, "state" | "grade">): boolean {
  return a.state === "done" && a.grade === "not_assigned";
}

export function gradeCandidatesText(candidates: string[]): string {
  return candidates.map((g) => (g === "none" ? "bez komplikací" : g)).join(" / ");
}

/** Warnings worth the doctor's attention (info-level notes are hidden), critical first, without duplicates. */
export function visibleWarnings(a: Pick<AnalysisInfo, "warning_details">): AnalysisInfo["warning_details"] {
  const seen = new Set<string>();
  const order = { critical: 0, warning: 1, info: 2 } as const;
  return (a.warning_details ?? [])
    .filter((w) => w.severity !== "info" && w.code !== "RUN_DISAGREEMENT")
    .filter((w) => (seen.has(w.message) ? false : (seen.add(w.message), true)))
    .sort((x, y) => order[x.severity] - order[y.severity]);
}
