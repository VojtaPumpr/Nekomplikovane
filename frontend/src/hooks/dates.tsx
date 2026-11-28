import { createContext, useContext, useMemo, type ReactNode } from "react";
import { dayLabel, dayText, relativeText } from "@/core/domain/days";

/** How days of the shown hospitalization are rendered (real dates when the op date is known). */
export interface DayFormat {
  opDate: string | null;
  /** "15. 3. 2025" (or "D+3" without op date) */
  day: (day: number) => string;
  /** "D+3 08:00" -> "15. 3. 2025 08:00" */
  rel: (rel: string | null | undefined) => string;
  /** tooltip with the relative day, e.g. "D+3" */
  hint: (day: number) => string;
}

function makeFormat(opDate: string | null | undefined): DayFormat {
  const op = opDate ?? null;
  return {
    opDate: op,
    day: (d) => dayText(d, op),
    rel: (r) => relativeText(r, op),
    hint: (d) => (d === 0 ? "den operace (D0)" : `${dayLabel(d)} – ${Math.abs(d)}. den ${d > 0 ? "po" : "před"} operaci`),
  };
}

const DayFormatContext = createContext<DayFormat>(makeFormat(null));

export function DayFormatProvider({ opDate, children }: { opDate: string | null | undefined; children: ReactNode }) {
  const value = useMemo(() => makeFormat(opDate), [opDate]);
  return <DayFormatContext.Provider value={value}>{children}</DayFormatContext.Provider>;
}

export function useDayFormat(): DayFormat {
  return useContext(DayFormatContext);
}
