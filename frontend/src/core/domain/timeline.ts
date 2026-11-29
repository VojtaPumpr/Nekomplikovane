import type { TimelineDay } from "../api/types";
import { dayText } from "./days";
import { pluralDays } from "./format";

export type TimelineRow =
  | { kind: "day"; key: string; day: TimelineDay }
  | { kind: "gap"; key: string; from: number; to: number; count: number; expanded: boolean; label: string }
  | { kind: "block"; key: string; section: "before_admission" | "after_discharge"; count: number; expanded: boolean; label: string };

export const COLLAPSE_THRESHOLD = 10;

function isEvent(d: TimelineDay): boolean {
  return d.is_admission || d.is_operation || d.is_discharge || d.complication_tone != null;
}

/**
 * Rows of the vertical timeline, newest day on top (spec 9.5):
 * - admission/operation/discharge/complication days always visible – a complication's
 *   later days with its citations too (``complication_course``) – plus the nearest
 *   recorded day before and after each complication day (not the calendar ±1: a day
 *   without documents does not exist in the list),
 * - with more than 10 hospital days the remaining days collapse into
 *   "… N dní (D+a až D+b)" rows (neutral: a complication may still be ongoing there),
 * - records before admission / after discharge are collapsed blocks at the bottom / top.
 */
export function buildTimelineRows(days: TimelineDay[], expanded: ReadonlySet<string>, opDate?: string | null): TimelineRow[] {
  const sorted = [...days].sort((a, b) => a.day - b.day);
  const hospital = sorted.filter((d) => d.section === "hospital");
  const before = sorted.filter((d) => d.section === "before_admission");
  const after = sorted.filter((d) => d.section === "after_discharge");

  const neighbours = new Set<number>();
  hospital.forEach((d, i) => {
    if (d.complication_tone == null) return;
    if (i > 0) neighbours.add(hospital[i - 1].day);
    if (i < hospital.length - 1) neighbours.add(hospital[i + 1].day);
  });
  const alwaysVisible = (d: TimelineDay) => isEvent(d) || neighbours.has(d.day);
  const collapse = hospital.length > COLLAPSE_THRESHOLD;

  // ascending list of items, then reversed (newest on top)
  const asc: TimelineRow[] = [];
  let run: TimelineDay[] = [];
  const flush = () => {
    if (!run.length) return;
    const from = run[0].day;
    const to = run[run.length - 1].day;
    const key = `gap:${from}:${to}`;
    const isOpen = expanded.has(key);
    if (isOpen) for (const d of run) asc.push({ kind: "day", key: `day:${d.day}`, day: d });
    asc.push({
      kind: "gap",
      key,
      from,
      to,
      count: run.length,
      expanded: isOpen,
      label: `… ${pluralDays(run.length)} (${from === to ? dayText(from, opDate) : `${dayText(from, opDate)} až ${dayText(to, opDate)}`})`,
    });
    run = [];
  };
  for (const d of hospital) {
    if (!collapse || alwaysVisible(d)) {
      flush();
      asc.push({ kind: "day", key: `day:${d.day}`, day: d });
    } else {
      run.push(d);
    }
  }
  flush();

  const rows: TimelineRow[] = [];
  if (after.length) {
    const key = "block:after_discharge";
    const isOpen = expanded.has(key);
    rows.push({ kind: "block", key, section: "after_discharge", count: after.length, expanded: isOpen, label: "Po propuštění" });
    if (isOpen) for (const d of [...after].reverse()) rows.push({ kind: "day", key: `day:${d.day}`, day: d });
  }
  // asc is [..., d_a, d_b, gap(a..b), ...]; reversed, an expanded gap header stays
  // directly above its days, newest first
  rows.push(...asc.reverse());
  if (before.length) {
    const key = "block:before_admission";
    const isOpen = expanded.has(key);
    rows.push({ kind: "block", key, section: "before_admission", count: before.length, expanded: isOpen, label: "Před přijetím" });
    if (isOpen) for (const d of [...before].reverse()) rows.push({ kind: "day", key: `day:${d.day}`, day: d });
  }
  return rows;
}

/** Title of a day row: "Den operace", "Komplikace – <quote>", "Epikríza · RTG nález"… */
export function dayTitle(d: TimelineDay): { title: string; text: string | null } {
  if (d.complication_course) return { title: "Průběh komplikace", text: d.complication_quote ?? null };
  if (d.complication_tone === "certain") return { title: "Komplikace", text: d.complication_quote ?? null };
  if (d.complication_tone === "suspected") return { title: "Suspektní komplikace", text: d.complication_quote ?? null };
  if (d.is_operation) return { title: "Den operace", text: d.summary ?? null };
  if (d.is_admission) return { title: "Den příjmu", text: d.summary ?? null };
  if (d.is_discharge) return { title: "Den propuštění", text: d.summary ?? null };
  return { title: d.summary_source === "ai" ? "Souhrn dne" : "Záznamy", text: d.summary ?? null };
}
