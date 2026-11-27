/** Day relative to surgery, always shown as D-3, D0, D+5. */
export function dayLabel(day: number): string {
  if (day === 0) return "D0";
  return day > 0 ? `D+${day}` : `D${day}`;
}
