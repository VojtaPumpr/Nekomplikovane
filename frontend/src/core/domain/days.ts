/** Days of a hospitalization.
 *
 * Internally every time is relative to the operation (D+0). With the calendar date of D+0
 * (`op_date` from the API) the UI shows real dates; without it (older server) it falls back
 * to D-3, D0, D+5. Pure functions – shared with the mobile app.
 */

/** Day relative to surgery: D-3, D0, D+5. */
export function dayLabel(day: number): string {
  if (day === 0) return "D0";
  return day > 0 ? `D+${day}` : `D${day}`;
}

function addDays(isoDate: string, days: number): Date | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(isoDate);
  if (!m) return null;
  // UTC arithmetic: no DST shifts, no Intl (Hermes/React Native friendly)
  return new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]) + days));
}

/** Calendar date of a relative day: "15. 3. 2025" (null without op date). */
export function dayDate(day: number, opDate: string | null | undefined): string | null {
  if (!opDate) return null;
  const d = addDays(opDate, day);
  return d ? `${d.getUTCDate()}. ${d.getUTCMonth() + 1}. ${d.getUTCFullYear()}` : null;
}

/** What the UI shows for a day: the date if known, else D±N. */
export function dayText(day: number, opDate: string | null | undefined): string {
  return dayDate(day, opDate) ?? dayLabel(day);
}

const REL_RE = /^\s*D\s*([+-]?\d+)(?:[ T-]+(\d{1,2}):(\d{2})(?::\d{2})?)?\s*$/i;

/** "D+3 08:00:00" -> "15. 3. 2025 08:00"; unknown formats are returned unchanged. */
export function relativeText(rel: string | null | undefined, opDate: string | null | undefined): string {
  if (!rel) return "";
  const m = REL_RE.exec(rel);
  if (!m) return rel;
  const day = Number(m[1]);
  const base = dayText(day, opDate);
  return m[2] ? `${base} ${m[2].padStart(2, "0")}:${m[3]}` : base;
}
