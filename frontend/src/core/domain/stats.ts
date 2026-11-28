/** Management statistics helpers (pure – shared with a future mobile app, no DOM). */
import type { IndicatorTable, Role, StatsRow, StatsSignal } from "../api/types";

/** Roles that may open the statistics page (backend enforces the same). */
export function canSeeStats(role: Role | undefined): boolean {
  return role === "management" || role === "admin";
}

/** Management works only with aggregated data – no patient list or detail. */
export function canSeePatients(role: Role | undefined): boolean {
  return role !== undefined && role !== "management";
}

export const SIGNAL_LABELS: Record<StatsSignal, string> = {
  red: "Celý interval spolehlivosti nad národní referencí – zaslouží bližší rozbor",
  orange: "Interval spolehlivosti zahrnuje národní referenci – statisticky nelze posoudit",
  green: "Celý interval spolehlivosti pod národní referencí",
};

/** Rows in display order: reference, groups, total. */
export function tableRows(t: IndicatorTable): StatsRow[] {
  return [t.reference, ...t.rows, t.total];
}

function csvCell(v: string): string {
  return /[;"\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v;
}

/** CSV with the same strings as the table (Czech Excel: ';' separator). */
export function indicatorCsv(t: IndicatorTable): string {
  const header = ["", ...t.columns.map((c) => c.label)];
  const lines = [header, ...tableRows(t).map((r) => [r.label, ...t.columns.map((c) => r.cells[c.key]?.text ?? "-")])];
  return lines.map((l) => l.map(csvCell).join(";")).join("\n") + "\n";
}

/** Column groups as consecutive spans, for the two-level header. */
export function columnGroups(t: IndicatorTable): { group: string; span: number }[] {
  const out: { group: string; span: number }[] = [];
  for (const c of t.columns) {
    const last = out[out.length - 1];
    if (last && last.group === c.group) last.span += 1;
    else out.push({ group: c.group, span: 1 });
  }
  return out;
}
