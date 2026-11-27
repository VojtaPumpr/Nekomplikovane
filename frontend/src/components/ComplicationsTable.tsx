import { useState } from "react";
import type { Complication, ComplicationsResponse, Quote } from "@/core/api/types";
import { dayLabel } from "@/core/domain/days";
import { complicationTone, gradeCellText, isPhysicianConfirmed } from "@/core/domain/grades";
import { IconCheck, IconChevron, IconMore, IconVerified, IconWarning } from "./Icons";
import { Button, Card, Spinner } from "./ui";

export interface ReviewHandlers {
  canReview: boolean;
  onConfirm: (c: Complication) => void;
  onReject: (c: Complication) => void;
  onRegrade: (c: Complication) => void;
  onHistory?: (c: Complication) => void;
  onUndo: (c: Complication) => void;
}

const ROW_BG = { certain: "bg-complication-certain-bg", suspected: "bg-complication-suspected-bg" };
const CELL = {
  certain: "bg-complication-certain-bg text-complication-certain border-complication-certain-border",
  suspected: "bg-complication-suspected-bg text-complication-suspected border-complication-suspected-border",
};

function Quotes({ quotes, onClick, c, kind }: { quotes: Quote[]; onClick?: (q: Quote, c: Complication) => void; c: Complication; kind: string }) {
  if (!quotes.length) return <span className="text-ink-muted">—</span>;
  return (
    <ul className="space-y-1">
      {quotes.map((q) => (
        <li key={q.citation_id}>
          <button type="button" onClick={() => onClick?.(q, c)} title={`${q.document_type} ${q.relative_time ?? ""}`}
            className="text-left underline decoration-dotted underline-offset-2 hover:decoration-solid" data-testid={`quote-${kind}`}>
            „{q.text}“
          </button>
        </li>
      ))}
    </ul>
  );
}

export function GradeCell({ c }: { c: Complication }) {
  const tone = complicationTone(c);
  return (
    <span className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-sm font-bold ${CELL[tone]}`} data-testid="grade-cell">
      {tone === "certain" ? <IconWarning title="Komplikace" /> : null}
      {gradeCellText(c)}
      {isPhysicianConfirmed(c) && <IconVerified title="Potvrzeno lékařem" />}
    </span>
  );
}

function RowMenu({ c, h }: { c: Complication; h: ReviewHandlers }) {
  const [open, setOpen] = useState(false);
  const items: [string, () => void][] = [];
  if (h.canReview) items.push(["Změnit stupeň", () => h.onRegrade(c)]);
  if (h.canReview && c.status !== "ai_suspected") items.push(["Zamítnout", () => h.onReject(c)]);
  if (h.canReview && c.can_undo) items.push(["Vrátit poslední akci", () => h.onUndo(c)]);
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

export function ReviewButtons({ c, h }: { c: Complication; h: ReviewHandlers }) {
  if (!h.canReview || c.status !== "ai_suspected") return null;
  return (
    <span className="flex flex-wrap gap-2">
      <Button variant="primary" onClick={() => h.onConfirm(c)}>Potvrdit</Button>
      <Button variant="danger" onClick={() => h.onReject(c)}>Zamítnout</Button>
    </span>
  );
}

/** Card used on mobile and above documents of a complication day. */
export function ComplicationCard({ c, h, onQuoteClick }: { c: Complication; h: ReviewHandlers; onQuoteClick?: (q: Quote, c: Complication) => void }) {
  const tone = complicationTone(c);
  return (
    <article className={`rounded-lg border p-3 ${ROW_BG[tone]} ${tone === "certain" ? "border-complication-certain-border" : "border-complication-suspected-border"}`}
      data-testid="complication-card" data-status={c.status}>
      <header className="mb-2 flex items-center justify-between gap-2">
        <span className="rounded-md bg-surface px-2 py-0.5 text-sm font-bold">{dayLabel(c.day)}</span>
        <span className="flex items-center gap-1"><GradeCell c={c} /><RowMenu c={c} h={h} /></span>
      </header>
      <div className="space-y-2 text-sm">
        <div><span className="text-xs font-bold uppercase text-ink-muted">Komplikace</span><Quotes quotes={c.complication_quotes} c={c} onClick={onQuoteClick} kind="complication" /></div>
        <div><span className="text-xs font-bold uppercase text-ink-muted">Intervence</span><Quotes quotes={c.intervention_quotes} c={c} onClick={onQuoteClick} kind="intervention" /></div>
      </div>
      <div className="mt-3"><ReviewButtons c={c} h={h} /></div>
    </article>
  );
}

export interface ComplicationsTableProps extends ReviewHandlers {
  data: ComplicationsResponse;
  onQuoteClick: (q: Quote, c: Complication) => void;
  onStartAnalysis?: () => void;
  startingAnalysis?: boolean;
}

export function ComplicationsTable(props: ComplicationsTableProps) {
  const { data, onQuoteClick, onStartAnalysis, startingAnalysis, ...h } = props;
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
        <table className="hidden w-full border-separate border-spacing-y-1 text-sm md:table" data-testid="complications-table">
          <thead>
            <tr className="bg-surface-muted text-left">
              <th className="rounded-l-md px-3 py-2">Den</th>
              <th className="px-3 py-2">Komplikace <span className="font-normal text-ink-muted">(přesná citace)</span></th>
              <th className="px-3 py-2">Intervence <span className="font-normal text-ink-muted">(přesná citace)</span></th>
              <th className="rounded-r-md px-3 py-2">Clavien–Dindo klasifikace</th>
            </tr>
          </thead>
          <tbody>
            {data.complications.map((c) => {
              const tone = complicationTone(c);
              return (
                <tr key={c.id} className={ROW_BG[tone]} data-testid="complication-row" data-status={c.status} data-tone={tone}>
                  <td className="rounded-l-md px-3 py-2 align-top"><span className="rounded-md bg-surface px-2 py-0.5 font-bold">{dayLabel(c.day)}</span></td>
                  <td className="px-3 py-2 align-top"><Quotes quotes={c.complication_quotes} c={c} onClick={onQuoteClick} kind="complication" /></td>
                  <td className="px-3 py-2 align-top"><Quotes quotes={c.intervention_quotes} c={c} onClick={onQuoteClick} kind="intervention" /></td>
                  <td className="rounded-r-md px-3 py-2 align-top">
                    <div className="flex flex-wrap items-center gap-2"><GradeCell c={c} /><RowMenu c={c} h={h} /></div>
                    <div className="mt-2"><ReviewButtons c={c} h={h} /></div>
                  </td>
                </tr>
              );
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
        <div className="min-w-0 flex-1">{body}</div>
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
                  <span>{dayLabel(c.day)} – <s>{c.complication_quotes[0]?.text ?? c.description}</s></span>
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
