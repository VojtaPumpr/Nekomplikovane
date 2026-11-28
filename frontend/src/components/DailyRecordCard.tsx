import type { DailyRecord } from "@/core/api/types";
import { dayLabel, dayText } from "@/core/domain/days";
import { formatLocalDateTime } from "@/core/domain/format";
import { IconCalendar, IconCheck, IconWarning } from "./Icons";
import { Button, Card } from "./ui";

export type DraftStatus = "idle" | "dirty" | "saving" | "saved" | "error";

const DRAFT_TEXT: Record<DraftStatus, string> = {
  idle: "",
  dirty: "Neuloženo",
  saving: "Ukládám koncept…",
  saved: "Koncept uložen",
  error: "Koncept se nepodařilo uložit – text zůstává v poli.",
};

/** Today's record (denní záznam): draft, paste yesterday's record, save into the documentation. */
export function DailyRecordCard({
  record, value, canEdit, draftStatus, saving, onChange, onPasteYesterday, onSave, onStartAnalysis, startingAnalysis,
}: {
  record: DailyRecord;
  value: string;
  canEdit: boolean;
  draftStatus: DraftStatus;
  saving: boolean;
  onChange: (text: string) => void;
  onPasteYesterday: () => void;
  onSave: () => void;
  onStartAnalysis?: () => void;
  startingAnalysis?: boolean;
}) {
  const prev = record.previous;
  const savedSame = !!record.saved && record.saved.text === value;
  return (
    <Card className="p-3 md:p-4" aria-label="Dnešní záznam" data-testid="daily-record">
      <h2 className="mb-1 flex flex-wrap items-center gap-2 text-lg font-bold text-primary">
        <IconCalendar width="1.3em" height="1.3em" /> Dnešní záznam
        <span className="text-sm font-normal text-ink-muted" title={dayLabel(record.day)}>
          {dayText(0, record.date)} ({dayLabel(record.day)})
        </span>
      </h2>
      {record.simulated && (
        <p className="mb-2 text-xs text-ink-muted">
          Hospitalizace je ukončená (demo data) – „dnešek“ je den po poslední epikríze.
        </p>
      )}
      <textarea
        className="min-h-40 w-full rounded-lg border border-surface-border bg-surface p-3 text-sm leading-relaxed disabled:bg-surface-muted"
        aria-label="Text dnešního záznamu"
        placeholder={canEdit ? "Dnešní epikríza / poznámky z vizity…" : "Dnešní záznam zatím nebyl napsán."}
        value={value}
        disabled={!canEdit}
        onChange={(e) => onChange(e.target.value)}
      />
      <div className="mt-2 flex flex-wrap items-center gap-2">
        {canEdit && (
          <>
            <Button type="button" onClick={onPasteYesterday} disabled={!prev}
              title={prev ? `Vloží záznam z ${prev.date ? dayText(0, prev.date) : dayLabel(prev.day)}` : "Předchozí záznam není k dispozici"}>
              Vložit včerejší záznam
            </Button>
            <Button type="button" variant="primary" onClick={onSave} disabled={saving || !value.trim() || savedSame}>
              {saving ? "Ukládám…" : record.saved ? "Uložit změny do dokumentace" : "Uložit do dokumentace"}
            </Button>
          </>
        )}
        <span className="text-sm text-ink-muted" role="status">{canEdit ? DRAFT_TEXT[draftStatus] : ""}</span>
      </div>
      {prev && canEdit && (
        <p className="mt-1 text-xs text-ink-muted">
          Včerejší záznam: {prev.date ? dayText(0, prev.date) : dayLabel(prev.day)}
          {prev.written_in_app ? " (zapsaný v aplikaci)" : " (epikríza z dokumentace)"}
        </p>
      )}
      {record.saved && (
        <p className="mt-2 flex items-center gap-1 text-sm text-no-complication" data-testid="daily-record-saved">
          <IconCheck width="1.1em" height="1.1em" />
          Uloženo do dokumentace{record.saved.saved_at ? ` ${formatLocalDateTime(record.saved.saved_at)}` : ""}
          {record.saved.saved_by ? ` – ${record.saved.saved_by}` : ""}
          {record.saved.version && record.saved.version !== "1" ? ` (verze ${record.saved.version})` : ""}
          {!savedSame && canEdit ? " · text v poli se od uloženého liší" : ""}
        </p>
      )}
      {record.analysis_outdated && (
        <p className="mt-2 flex flex-wrap items-center gap-2 text-sm text-complication-suspected">
          <IconWarning width="1.1em" height="1.1em" /> Analýza komplikací tento záznam ještě nezahrnuje.
          {onStartAnalysis && (
            <Button type="button" variant="ghost" onClick={onStartAnalysis} disabled={startingAnalysis}>
              {startingAnalysis ? "Spouštím…" : "Spustit analýzu znovu"}
            </Button>
          )}
        </p>
      )}
    </Card>
  );
}
