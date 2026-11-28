import { useCallback, useMemo, useState } from "react";
import type { Complication, Quote } from "@/core/api/types";
import { buildTimelineRows } from "@/core/domain/timeline";
import { formatDate } from "@/core/domain/format";
import { ComplicationsTable, type ReviewHandlers } from "@/components/ComplicationsTable";
import { DayPanel } from "@/components/DayPanel";
import { IconClipboard } from "@/components/Icons";
import { ConfirmGradeDialog, HistoryDialog, RegradeDialog, RejectDialog } from "@/components/ReviewDialogs";
import { Timeline } from "@/components/Timeline";
import { Card, ErrorState, Skeleton } from "@/components/ui";
import { useAuth } from "@/hooks/api";
import { DayFormatProvider } from "@/hooks/dates";
import { useComplications, useDay, useOperation, useReviewAction, useStartAnalysis, useTimeline, type ReviewAction } from "@/hooks/queries";
import { useToast } from "./toast";

type Dialog = { kind: "reject" | "regrade" | "history" | "confirmGrade"; c: Complication } | null;

/** Complication table + timeline of one hospitalization (current or previous). */
export function EncounterSection({ encounterId, title, between, showPeriod = true }: {
  encounterId: string;
  title: string;
  between?: React.ReactNode;
  showPeriod?: boolean;
}) {
  const { user } = useAuth();
  const toast = useToast();
  const comps = useComplications(encounterId);
  const timeline = useTimeline(encounterId);
  const review = useReviewAction(encounterId);
  const start = useStartAnalysis(encounterId);
  const [openDay, setOpenDay] = useState<number | null>(null);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [focus, setFocus] = useState<string | null>(null);
  const [dialog, setDialog] = useState<Dialog>(null);
  const day = useDay(encounterId, openDay);
  const isOpDay = openDay !== null && openDay === timeline.data?.operation_day;
  const operation = useOperation(encounterId, isOpDay);

  const run = useCallback(
    (c: Complication, action: ReviewAction, text: string) =>
      review.mutate({ id: c.id, action }, {
        onSuccess: () => toast({ text, actionLabel: "Vrátit", onAction: () => review.mutate({ id: c.id, action: { kind: "undo" } }) }),
        onError: (e) => toast({ text: `Akce se nezdařila: ${(e as Error).message}` }),
      }),
    [review, toast],
  );

  const handlers: ReviewHandlers = {
    canReview: user?.role === "doctor",
    onConfirm: (c) => (c.grade_candidates.length > 1 ? setDialog({ kind: "confirmGrade", c }) : run(c, { kind: "confirm" }, "Komplikace potvrzena")),
    onReject: (c) => setDialog({ kind: "reject", c }),
    onRegrade: (c) => setDialog({ kind: "regrade", c }),
    onHistory: user?.role === "patient" ? undefined : (c) => setDialog({ kind: "history", c }),
    onUndo: (c) => review.mutate({ id: c.id, action: { kind: "undo" } }),
    onRemoveCitation: (c, q) => run(c, { kind: "remove_citation", citationId: q.citation_id }, "Citace odebrána jako nerelevantní"),
    onRestoreCitation: (c, q) => run(c, { kind: "restore_citation", citationId: q.citation_id }, "Citace obnovena"),
  };

  const openQuote = useCallback((q: Quote) => {
    if (q.day == null) return;
    setOpenDay(q.day);
    setFocus(q.citation_id);
    // if the day is hidden in a collapsed group, expand all groups
    setExpanded((s) => new Set([...s, "block:before_admission", "block:after_discharge",
      ...(timeline.data ? buildTimelineRows(timeline.data.days, new Set(), timeline.data.op_date).filter((r) => r.kind === "gap").map((r) => r.key) : [])]));
    setTimeout(() => document.getElementById(`day-${q.day}`)?.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
  }, [timeline.data]);

  const rows = useMemo(() => (timeline.data ? buildTimelineRows(timeline.data.days, expanded, timeline.data.op_date) : []), [timeline.data, expanded]);

  return (
    <DayFormatProvider opDate={timeline.data?.op_date}>
    <div className="space-y-3">
      {comps.isLoading ? <Card><Skeleton /></Card> : comps.isError || !comps.data ? (
        <Card><ErrorState onRetry={() => comps.refetch()} /></Card>
      ) : (
        <ComplicationsTable data={comps.data} {...handlers} onQuoteClick={openQuote} showAnalysisNotes={user?.role !== "patient"}
          onStartAnalysis={() => start.mutate()} startingAnalysis={start.isPending} />
      )}
      {between}
      <Card className="p-3 md:p-4" aria-label={title}>
        <h2 className="mb-3 flex flex-wrap items-center gap-2 text-lg font-bold text-primary">
          <IconClipboard width="1.4em" height="1.4em" /> {title}
          {showPeriod && timeline.data && (
            <span className="text-sm font-normal text-ink-muted">
              (příjem: {formatDate(timeline.data.period_start)} – {timeline.data.period_end ? formatDate(timeline.data.period_end) : "dosud"})
            </span>
          )}
        </h2>
        {timeline.isLoading ? <Skeleton lines={6} /> : timeline.isError ? <ErrorState onRetry={() => timeline.refetch()} /> : (
          <Timeline
            rows={rows}
            openDay={openDay}
            onToggleDay={(d) => { setOpenDay(openDay === d ? null : d); setFocus(null); }}
            onToggleGroup={(k) => setExpanded((s) => { const n = new Set(s); if (n.has(k)) n.delete(k); else n.add(k); return n; })}
            renderDay={() => (
              <DayPanel detail={day.data} loading={day.isLoading || (isOpDay && operation.isLoading)} error={day.isError}
                onRetry={() => day.refetch()} operation={isOpDay ? operation.data : undefined}
                focusCitationId={focus} />
            )}
          />
        )}
      </Card>
      {dialog?.kind === "reject" && (
        <RejectDialog c={dialog.c} onCancel={() => setDialog(null)} onSubmit={(reason, text) => {
          setDialog(null);
          run(dialog.c, { kind: "reject", reason, text }, "Návrh zamítnut");
        }} />
      )}
      {dialog?.kind === "regrade" && (
        <RegradeDialog c={dialog.c} onCancel={() => setDialog(null)} onSubmit={(grade, reason, text) => {
          setDialog(null);
          run(dialog.c, { kind: "regrade", grade, reason, text }, `Stupeň změněn na ${grade}`);
        }} />
      )}
      {dialog?.kind === "confirmGrade" && (
        <ConfirmGradeDialog c={dialog.c} onCancel={() => setDialog(null)} onSubmit={(grade) => {
          setDialog(null);
          run(dialog.c, { kind: "confirm", grade }, "Komplikace potvrzena");
        }} />
      )}
      {dialog?.kind === "history" && <HistoryDialog c={dialog.c} onClose={() => setDialog(null)} />}
    </div>
    </DayFormatProvider>
  );
}
