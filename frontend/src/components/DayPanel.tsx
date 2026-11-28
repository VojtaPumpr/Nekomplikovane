import type { DayDetail, OperationView } from "@/core/api/types";
import { useDayFormat } from "@/hooks/dates";
import { DocumentText } from "./DocumentText";
import { IconCheck, IconScissors } from "./Icons";
import { Card, ErrorState, Skeleton } from "./ui";

export function OperationCards({ op, focusCitationId }: { op: OperationView; focusCitationId?: string | null }) {
  const fmt = useDayFormat();
  return (
    <div className="space-y-2">
      <Card className="p-3" data-testid="intraoperative-card">
        <h4 className="mb-1 flex items-center gap-2 font-bold text-primary"><IconScissors /> Perioperační komplikace</h4>
        {op.events.length > 0 ? (
          <ul className="space-y-1 text-sm">
            {op.events.map((e) => <li key={e.quote.citation_id}>{e.description}: „{e.quote.text}“ <span className="text-ink-muted">({fmt.rel(e.quote.relative_time)})</span></li>)}
          </ul>
        ) : op.no_complications_stated ? (
          <p className="flex items-center gap-1 text-sm text-no-complication"><IconCheck /> Bez perioperačních komplikací – „{op.no_complications_stated.text}“</p>
        ) : (
          <p className="text-sm text-ink-muted">{op.analysis_state === "done" ? "V dokumentaci nenalezeno." : "Analýza nedostupná."}</p>
        )}
        <p className="mt-1 text-xs text-ink-muted">Perioperační události se nehodnotí stupněm Clavien–Dindo.</p>
      </Card>
      {op.protocols.map((p) => (
        <Card key={p.id} className="p-3">
          <h4 className="mb-2 font-bold text-primary">Operační protokol <span className="font-normal text-ink-muted">{fmt.rel(p.relative_time)}</span></h4>
          <DocumentText doc={p} focusCitationId={focusCitationId} />
        </Card>
      ))}
    </div>
  );
}

/** Documents of one day with highlighted citations. The complication itself is shown only in the
 * table above the timeline – not repeated here (feedback: the box above the document was redundant). */
export function DayPanel({
  detail, loading, error, onRetry, operation, focusCitationId,
}: {
  detail?: DayDetail; loading: boolean; error?: boolean; onRetry?: () => void; operation?: OperationView;
  focusCitationId?: string | null;
}) {
  const fmt = useDayFormat();
  if (loading) return <Skeleton lines={4} />;
  if (error || !detail) return <ErrorState onRetry={onRetry} />;
  const docs = detail.documents.filter((d) => !(operation && d.document_type === "OPE.Protokol"));
  return (
    <div className="space-y-2" data-testid="day-panel">
      {operation && <OperationCards op={operation} focusCitationId={focusCitationId} />}
      {docs.map((d) => (
        <Card key={d.id} className="p-3">
          <h4 className="mb-2 font-bold text-primary">{d.document_type_label} <span className="font-normal text-ink-muted">{fmt.rel(d.relative_time)}</span></h4>
          <DocumentText doc={d} focusCitationId={focusCitationId} />
        </Card>
      ))}
      {!docs.length && !operation && <p className="text-sm text-ink-muted">Žádné dokumenty.</p>}
    </div>
  );
}
