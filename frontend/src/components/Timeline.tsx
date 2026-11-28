import type { ReactNode } from "react";
import type { TimelineDay } from "@/core/api/types";
import { useDayFormat } from "@/hooks/dates";
import { dayTitle, type TimelineRow } from "@/core/domain/timeline";
import { IconBed, IconChevron, IconClipboard, IconDoor, IconScissors, IconSparkle, IconWarning } from "./Icons";

function DayIcon({ d }: { d: TimelineDay }) {
  if (d.complication_tone) return <IconWarning />;
  if (d.is_operation) return <IconScissors />;
  if (d.is_admission) return <IconBed />;
  if (d.is_discharge) return <IconDoor />;
  return <IconClipboard />;
}

const TONE_ROW = {
  certain: "bg-complication-certain-bg",
  suspected: "bg-complication-suspected-bg",
};

export interface TimelineProps {
  rows: TimelineRow[];
  openDay: number | null;
  onToggleDay: (day: number) => void;
  onToggleGroup: (key: string) => void;
  renderDay: (day: number) => ReactNode;
}

export function Timeline({ rows, openDay, onToggleDay, onToggleGroup, renderDay }: TimelineProps) {
  const fmt = useDayFormat();
  return (
    <ol className="relative space-y-1 md:ml-3 md:border-l-2 md:border-surface-border md:pl-4" data-testid="timeline">
      {rows.map((r) => {
        if (r.kind === "day") {
          const d = r.day;
          const { title, text } = dayTitle(d);
          const open = openDay === d.day;
          return (
            <li key={r.key} id={`day-${d.day}`} data-testid="timeline-day" data-day={d.day} data-tone={d.complication_tone ?? ""}>
              <button type="button" aria-expanded={open} onClick={() => onToggleDay(d.day)}
                className={`flex w-full items-start gap-3 rounded-lg px-2 py-2 text-left hover:ring-1 hover:ring-surface-border ${d.complication_tone ? TONE_ROW[d.complication_tone] : ""}`}>
                <span title={fmt.hint(d.day)} className={`shrink-0 whitespace-nowrap rounded-md px-2 py-0.5 text-center text-sm font-bold ${fmt.opDate ? "w-24" : "w-14"} ${d.complication_tone ? "bg-surface" : "bg-surface-muted"}`}>{fmt.day(d.day)}</span>
                <span className="mt-0.5 shrink-0 text-primary"><DayIcon d={d} /></span>
                <span className="min-w-0 flex-1 text-sm">
                  <strong>{title}</strong>
                  {text ? <> – {d.complication_tone ? `„${text}“` : text}</> : null}
                  {d.summary_source === "ai" && !d.complication_tone && (
                    <span className="ml-2 inline-flex items-center gap-0.5 rounded bg-info-bg px-1 text-xs text-info" title="Souhrn vygenerovaný AI">
                      <IconSparkle /> AI souhrn
                    </span>
                  )}
                </span>
                <IconChevron open={open} />
              </button>
              {open && <div className="mt-2 pb-3 md:pl-2">{renderDay(d.day)}</div>}
            </li>
          );
        }
        return (
          <li key={r.key} data-testid={`timeline-${r.kind}`}>
            <button type="button" aria-expanded={r.expanded} onClick={() => onToggleGroup(r.key)}
              className="flex w-full items-center gap-2 rounded-lg px-2 py-2 text-left text-sm text-ink-muted hover:bg-surface-muted">
              <IconChevron open={r.expanded} />
              {r.kind === "gap" ? r.label : `${r.label} (${r.count})`}
            </button>
          </li>
        );
      })}
    </ol>
  );
}
