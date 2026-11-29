import { useState } from "react";
import { AnalysisNotes } from "./AnalysisNotes";
import type { Complication, ComplicationsResponse, Quote } from "@/core/api/types";
import { useDayFormat } from "@/hooks/dates";
import { complicationQuotesByDay, complicationTone, gradeCellText, isPhysicianConfirmed } from "@/core/domain/grades";
import { IconCheck, IconChevron, IconMore, IconVerified, IconWarning } from "./Icons";
import { Button, Card, Spinner } from "./ui";

export interface ReviewHandlers {
  canReview: boolean;
  onConfirm: (c: Complication) => void;
  onReject: (c: Complication) => void;
  onRegrade: (c: Complication) => void;
  onHistory?: (c: Complication) => void;
  onUndo: (c: Complication) => void;
  /** Physician removes an AI citation as not relevant / brings it back. */
  onRemoveCitation?: (c: Complication, q: Quote) => void;
  onRestoreCitation?: (c: Complication, q: Quote) => void;
}

const ROW_BG = { certain: "bg-complication-certain-bg", suspected: "bg-complication-suspected-bg" };
const CELL = {
  certain: "bg-complication-certain-bg text-complication-certain border-complication-certain-border",
  suspected: "bg-complication-suspected-bg text-complication-suspected border-complication-suspected-border",
};

function Quotes({ quotes, onClick, c, kind, h }: {
  quotes: Quote[]; onClick?: (q: Quote, c: Complication) => void; c: Complication; kind: string; h?: ReviewHandlers;
}) {
  const fmt = useDayFormat();
  if (!quotes.length) return <span className="text-ink-muted">—</span>;
  const canRemove = !!(h?.canReview && h.onRemoveCitation && c.status !== "rejected");
  return (
    <ul className="space-y-1">
      {quotes.map((q) => (
        <li key={q.citation_id} className="group flex items-start gap-1">
          <button type="button" onClick={() => onClick?.(q, c)} title={`${q.document_type} ${fmt.rel(q.relative_time)}`.trim()}
            className="text-left underline decoration-dotted underline-offset-2 hover:decoration-solid" data-testid={`quote-${kind}`}>
            {q.text}
          </button>
          {canRemove && (
            <button type="button" onClick={() => h!.onRemoveCitation!(c, q)} data-testid="remove-citation"
              aria-label={`Odebrat citaci „${q.text}“ jako nerelevantní`} title="Odebrat citaci jako nerelevantní"
              className="shrink-0 rounded px-1 leading-5 text-ink-muted opacity-60 hover:bg-white/70 hover:text-complication-certain hover:opacity-100 focus:opacity-100">
              ×
            </button>
          )}
        </li>
      ))}
    </ul>
  );
}

/** AI citations the physician removed as irrelevant – struck through, can be restored. */
function RemovedQuotes({ c, h }: { c: Complication; h: ReviewHandlers }) {
  const removed = c.removed_quotes ?? [];
  if (!removed.length || !h.canReview) return null;
  return (
    <details className="mt-1 text-xs text-ink-muted" data-testid="removed-quotes">
      <summary className="cursor-pointer">Odebrané citace ({removed.length})</summary>
      <ul className="mt-1 space-y-1">
        {removed.map((q) => (
          <li key={q.citation_id} className="flex flex-wrap items-center gap-2">
            <s>{q.text}</s>
            {h.onRestoreCitation && (
              <button type="button" className="underline" onClick={() => h.onRestoreCitation!(c, q)}>Obnovit</button>
            )}
          </li>
        ))}
      </ul>
    </details>
  );
}

/** Only the Clavien–Dindo grade (no icons – confirmation has its own column). */
export function GradeCell({ c }: { c: Complication }) {
  const tone = complicationTone(c);
  return (
    <span className={`inline-flex items-center rounded-md border px-2 py-0.5 text-sm font-bold ${CELL[tone]}`} data-testid="grade-cell">
      {gradeCellText(c)}
    </span>
  );
}

/** "Potvrzeno lékařem": checkbox for the doctor (ticking it confirms), read-only mark for others.
 *  A confirmed complication can be revoked (undo of the last action) while can_undo is true. */
export function ConfirmCell({ c, h }: { c: Complication; h: ReviewHandlers }) {
  const confirmed = isPhysicianConfirmed(c);
  if (h.canReview && c.status !== "rejected") {
    if (confirmed && c.can_undo) {
      return (
        <label className="inline-flex cursor-pointer items-center gap-1.5 text-sm font-semibold text-primary" data-testid="confirm-cell"
          title="Odvolat potvrzení (vrátí poslední akci)">
          <input type="checkbox" className="h-4 w-4 accent-primary" checked
            aria-label="Odvolat potvrzení" onChange={() => h.onUndo(c)} />
          <><IconVerified title="Potvrzeno lékařem" /> Potvrzeno</>
        </label>
      );
    }
    if (confirmed) {
      return (
        <label className="inline-flex items-center gap-1.5 text-sm font-semibold text-primary" data-testid="confirm-cell" title="Potvrzeno lékařem">
          <input type="checkbox" className="h-4 w-4 accent-primary" checked disabled aria-label="Potvrdit komplikaci" onChange={() => {}} />
          <IconVerified title="Potvrzeno lékařem" /> Potvrzeno
        </label>
      );
    }
    // the doctor decides here: confirm or reject (rejecting opens the dialog with the reason)
    return (
      <span className="flex flex-col gap-1" data-testid="confirm-cell">
        {c.confirmation_revoked && (
          <span className="text-xs font-semibold text-complication-suspected" data-testid="confirmation-revoked">
            Citace změněny – potvrďte znovu
          </span>
        )}
        <label className="inline-flex cursor-pointer items-center gap-1.5 text-sm" title="Potvrdit komplikaci">
          <input type="checkbox" className="h-4 w-4 accent-primary" checked={false}
            aria-label="Potvrdit komplikaci" onChange={() => h.onConfirm(c)} />
          <span className="text-ink-muted">Potvrdit</span>
        </label>
        <label className="inline-flex cursor-pointer items-center gap-1.5 text-sm" title="Zamítnout komplikaci">
          <input type="checkbox" className="h-4 w-4 accent-complication-certain" checked={false}
            aria-label="Zamítnout komplikaci" onChange={() => h.onReject(c)} />
          <span className="text-ink-muted">Zamítnout</span>
        </label>
      </span>
    );
  }
  return confirmed ? (
    <span className="inline-flex items-center gap-1 text-sm font-semibold text-primary" data-testid="confirm-cell">
      <IconVerified title="Potvrzeno lékařem" /> Potvrzeno
    </span>
  ) : <span className="text-ink-muted" data-testid="confirm-cell">—</span>;
}

function RowMenu({ c, h }: { c: Complication; h: ReviewHandlers }) {
  const [open, setOpen] = useState(false);
  const confirmed = isPhysicianConfirmed(c);
  const items: [string, () => void][] = [];
  if (h.canReview && !confirmed) {
    items.push(["Změnit stupeň", () => h.onRegrade(c)]);
  }
  if (h.canReview && c.can_undo) items.push([confirmed ? "Odvolat potvrzení" : "Vrátit poslední akci", () => h.onUndo(c)]);
  if (h.onHistory) items.push(["Historie", () => h.onHistory!(c)]);
  if (!items.length) return null;
  return (
    <span className="relative">
      <button type="button" aria-label="Další akce" aria-haspopup="menu" className="rounded p-1 hover:bg-white/60" onClick={() => setOpen((v) => !v)}>
        <IconMore />
      </button>
      {open && (
        <span role="menu" className="absolute right-0 z-20 mt-1 flex w-48 flex-col rounded-lg border border-surface-border bg-surface p-1 shadow-lg">
          {items.map(([label, fn]) => (
            <button key={label} role="menuitem" type="button" className="rounded px-3 py-2 text-left text-sm hover:bg-surface-muted"
              onClick={() => { setOpen(false); fn(); }}>{label}</button>
          ))}
        </span>
      )}
    </span>
  );
}

/** Card used on mobile and above documents of a complication day. */
export function ComplicationCard({ c, h, onQuoteClick }: { c: Complication; h: ReviewHandlers; onQuoteClick?: (q: Quote, c: Complication) => void }) {
  const tone = complicationTone(c);
  const fmt = useDayFormat();
  return (
    <article className={`rounded-lg border p-3 ${ROW_BG[tone]} ${tone === "certain" ? "border-complication-certain-border" : "border-complication-suspected-border"}`}
      data-testid="complication-card" data-status={c.status}>
      <header className="mb-2 flex items-center justify-between gap-2">
        <span className="whitespace-nowrap rounded-md bg-surface px-2 py-0.5 text-sm font-bold" title={fmt.hint(c.day)}>{fmt.day(c.day)}</span>
        <span className="flex items-center gap-1"><GradeCell c={c} /><RowMenu c={c} h={h} /></span>
      </header>
      <div className="mb-2"><ConfirmCell c={c} h={h} /></div>
      <div className="space-y-2 text-sm">
        <div>
          <span className="text-xs font-bold uppercase text-ink-muted">Komplikace a jejich intervence</span>
          {complicationQuotesByDay(c).map((g) => (
            <div key={g.day} className="mt-1 flex items-start gap-2" data-testid="complication-day">
              <span className="mt-0.5 shrink-0 whitespace-nowrap rounded-md bg-surface px-1.5 text-xs font-bold" title={fmt.hint(g.day)}>{fmt.day(g.day)}</span>
              <Quotes quotes={g.quotes} c={c} onClick={onQuoteClick} kind="complication" h={h} />
            </div>
          ))}
        </div>
        <RemovedQuotes c={c} h={h} />
      </div>
    </article>
  );
}

export interface ComplicationsTableProps extends ReviewHandlers {
  data: ComplicationsResponse;
  onQuoteClick: (q: Quote, c: Complication) => void;
  onStartAnalysis?: () => void;
  startingAnalysis?: boolean;
  /** Abstention and analysis warnings – for staff, not for patients. */
  showAnalysisNotes?: boolean;
}

export function ComplicationsTable(props: ComplicationsTableProps) {
  const fmt = useDayFormat();
  const { data, onQuoteClick, onStartAnalysis, startingAnalysis, showAnalysisNotes, ...h } = props;
  const [showRejected, setShowRejected] = useState(false);
  const st = data.analysis.state;

  let body: React.ReactNode;
  if (st === "queued" || st === "running") {
    body = <Spinner label="AI analýza probíhá…" />;
  } else if (st === "failed") {
    body = (
      <div className="flex flex-wrap items-center gap-3 rounded-lg bg-unavailable-bg p-4 text-sm" data-testid="analysis-failed">
        <span>Analýza selhala{data.analysis.error ? `: ${data.analysis.error}` : "."}</span>
        {h.canReview && onStartAnalysis && <Button onClick={onStartAnalysis} disabled={startingAnalysis}>Spustit znovu</Button>}
      </div>
    );
  } else if (st === "none") {
    body = (
      <div className="flex flex-wrap items-center gap-3 rounded-lg bg-unavailable-bg p-4 text-sm" data-testid="analysis-unavailable">
        <span>Analýza nedostupná – hospitalizace zatím nebyla analyzována.</span>
        {h.canReview && onStartAnalysis && <Button onClick={onStartAnalysis} disabled={startingAnalysis}>Spustit analýzu</Button>}
      </div>
    );
  } else if (data.complications.length === 0) {
    body = data.overall_grade.tone === "pending_review" ? (
      <div className="rounded-lg bg-unavailable-bg p-4 text-sm">Výsledek analýzy čeká na kontrolu lékařem.</div>
    ) : (
      <div className="flex items-center gap-2 rounded-lg border border-no-complication-border bg-no-complication-bg p-4 font-bold text-no-complication" data-testid="no-complications">
        <IconCheck /> Bez komplikací
      </div>
    );
  } else {
    body = (
      <>
        <table className="hidden w-full border-separate border-spacing-0 text-sm md:table" data-testid="complications-table">
          <thead>
            <tr className="bg-surface-muted text-left">
              <th className="rounded-l-md px-3 py-2">Den</th>
              <th className="px-3 py-2">Komplikace a jejich intervence</th>
              <th className="px-3 py-2">Clavien–Dindo klasifikace</th>
              <th className="rounded-r-md px-3 py-2">Potvrzeno lékařem</th>
            </tr>
          </thead>
          <tbody>
            {data.complications.map((c) => {
              const tone = complicationTone(c);
              const days = complicationQuotesByDay(c);
              const span = days.length;
              // one row per day of the complication's citations; grade and confirmation span them all.
              // Rows of one complication touch (no gap/line); a spacer row separates complications.
              const last = span - 1;
              return [
                <tr key={`${c.id}:gap`} aria-hidden="true"><td colSpan={4} className="h-1 p-0" /></tr>,
                ...days.map((g, i) => (
                  <tr key={`${c.id}:${g.day}`} className={ROW_BG[tone]} data-testid={i === 0 ? "complication-row" : "complication-day-row"}
                    data-status={c.status} data-tone={tone} data-day={g.day}>
                    <td className={`px-3 py-2 align-top ${i === 0 ? "rounded-tl-md" : ""} ${i === last ? "rounded-bl-md" : ""}`}>
                      <span className="whitespace-nowrap rounded-md bg-surface px-2 py-0.5 font-bold" title={fmt.hint(g.day)}>{fmt.day(g.day)}</span>
                    </td>
                    <td className="px-3 py-2 align-top">
                      <Quotes quotes={g.quotes} c={c} onClick={onQuoteClick} kind="complication" h={h} />
                      {i === last && <RemovedQuotes c={c} h={h} />}
                    </td>
                    {i === 0 && (
                      <>
                        <td className="px-3 py-2 align-top" rowSpan={span}>
                          <div className="flex flex-wrap items-center gap-2"><GradeCell c={c} /><RowMenu c={c} h={h} /></div>
                        </td>
                        <td className="rounded-r-md px-3 py-2 align-top" rowSpan={span}><ConfirmCell c={c} h={h} /></td>
                      </>
                    )}
                  </tr>
                )),
              ];
            })}
          </tbody>
        </table>
        <div className="space-y-2 md:hidden" data-testid="complications-cards">
          {data.complications.map((c) => <ComplicationCard key={c.id} c={c} h={h} onQuoteClick={onQuoteClick} />)}
        </div>
      </>
    );
  }

  return (
    <Card className="p-3 md:p-4" aria-label="Upozornění – komplikace">
      <div className="flex items-start gap-3">
        <span className="mt-1 text-complication-certain"><IconWarning width="1.8em" height="1.8em" title="Upozornění" /></span>
        <div className="min-w-0 flex-1">
          {showAnalysisNotes && st === "done" && <AnalysisNotes analysis={data.analysis} />}
          {body}
        </div>
      </div>
      {data.rejected.length > 0 && (
        <div className="mt-3 border-t border-surface-border pt-2">
          <button type="button" className="flex items-center gap-1 text-sm font-semibold text-ink-muted" aria-expanded={showRejected}
            onClick={() => setShowRejected((v) => !v)}>
            <IconChevron open={showRejected} /> Zamítnuté návrhy ({data.rejected.length})
          </button>
          {showRejected && (
            <ul className="mt-2 space-y-1 text-sm text-ink-muted" data-testid="rejected-list">
              {data.rejected.map((c) => (
                <li key={c.id} className="flex flex-wrap items-center justify-between gap-2 rounded bg-surface-muted px-3 py-2">
                  <span>{fmt.day(c.day)} – <s>{c.complication_quotes[0]?.text ?? c.description}</s></span>
                  <span className="flex gap-2">
                    {h.onHistory && <Button variant="ghost" onClick={() => h.onHistory!(c)}>Historie</Button>}
                    {h.canReview && c.can_undo && <Button variant="ghost" onClick={() => h.onUndo(c)}>Vrátit</Button>}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </Card>
  );
}
