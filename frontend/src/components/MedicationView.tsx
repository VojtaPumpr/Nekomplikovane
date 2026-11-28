import type { MedicationResponse, Quote } from "@/core/api/types";
import { useDayFormat } from "@/hooks/dates";
import { groupMedication } from "@/core/domain/medication";
import { IconWarning } from "./Icons";
import { Card } from "./ui";

/** Name of a drug / allergen; when it comes from the text, a click opens the original document. */
function SourceName({ name, quote, onQuote }: { name: string; quote: Quote | null; onQuote: (q: Quote) => void }) {
  const fmt = useDayFormat();
  if (!quote) return <strong>{name}</strong>;
  return (
    <button type="button" onClick={() => onQuote(quote)} data-testid="source-name"
      title={`Zobrazit v dokumentu ${quote.document_type} ${fmt.rel(quote.relative_time)}`.trim()}
      className="text-left font-bold underline decoration-dotted underline-offset-2 hover:decoration-solid">
      {name}
    </button>
  );
}

export function MedicationView({
  data, onQuote,
}: { data: MedicationResponse; onQuote: (q: Quote) => void }) {
  const fmt = useDayFormat();
  const phases = groupMedication(data.items);
  return (
    <div className="space-y-3">
      {data.analysis_state !== "done" && (
        <p className="rounded-lg bg-unavailable-bg p-3 text-sm">Analýza textu neproběhla – zobrazena jen medikace z eReceptu.</p>
      )}
      <Card className="border-complication-certain-border bg-complication-certain-bg p-3" data-testid="allergies-panel">
        <h2 className="mb-1 flex items-center gap-2 font-bold text-complication-certain"><IconWarning /> Alergie</h2>
        {data.allergies.length ? (
          <ul className="space-y-1 text-sm">
            {data.allergies.map((a, i) => (
              <li key={i}><SourceName name={a.substance} quote={a.quote} onQuote={onQuote} />{a.reaction ? ` – ${a.reaction}` : ""}</li>
            ))}
          </ul>
        ) : <p className="text-sm">Nezaznamenány.</p>}
      </Card>
      {phases.map((ph) => (
        <Card key={ph.phase} className="p-3" data-testid={`phase-${ph.phase}`}>
          <h2 className="mb-2 text-lg font-bold text-primary">{ph.label}</h2>
          <div className="space-y-2">
            {ph.items.length === 0 && <p className="text-sm text-ink-muted" data-testid="phase-empty">Žádná medikace v dokumentaci.</p>}
            {ph.items.length > 0 && (
              <ul className="divide-y divide-surface-border text-sm">
                {ph.items.map((m) => (
                  <li key={m.id} className="flex flex-wrap items-baseline gap-x-3 py-1">
                    {m.source === "eRecept" && <span className="rounded bg-surface-muted px-1.5 text-xs" data-testid="erecept-label">eRecept</span>}
                    <SourceName name={m.name} quote={m.quote} onQuote={onQuote} />
                    {m.dose && <span>{m.dose}</span>}
                    {m.day != null && <span className="text-ink-muted" title={fmt.hint(m.day)}>{fmt.day(m.day)}</span>}
                    {m.atc && (ph.phase === "discharge" ? (
                      <details className="text-xs text-ink-muted" data-testid="atc-details">
                        <summary className="cursor-pointer select-none underline decoration-dotted underline-offset-2">ATC</summary>
                        <span>ATC {m.atc}{m.atc_is_guess ? " (odhad)" : ""}</span>
                      </details>
                    ) : (
                      <span className="text-xs text-ink-muted">ATC {m.atc}{m.atc_is_guess ? " (odhad)" : ""}</span>
                    ))}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Card>
      ))}
    </div>
  );
}
