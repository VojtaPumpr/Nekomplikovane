import type { MedicationResponse, Quote } from "@/core/api/types";
import { dayLabel } from "@/core/domain/days";
import { groupMedication } from "@/core/domain/medication";
import { IconWarning } from "./Icons";
import { Card } from "./ui";

function Source({ quote, onQuote }: { quote: Quote | null; onQuote: (q: Quote) => void }) {
  if (!quote) return <span className="rounded bg-surface-muted px-1.5 text-xs">eRecept</span>;
  return (
    <button type="button" className="text-left text-xs text-ink-muted underline decoration-dotted" onClick={() => onQuote(quote)}>
      „{quote.text}“ ({quote.relative_time})
    </button>
  );
}

export function MedicationView({
  data, monitoredOnly, onToggleMonitored, onQuote,
}: { data: MedicationResponse; monitoredOnly: boolean; onToggleMonitored: (v: boolean) => void; onQuote: (q: Quote) => void }) {
  const phases = groupMedication(data.items, monitoredOnly);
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
              <li key={i}><strong>{a.substance}</strong>{a.reaction ? ` – ${a.reaction}` : ""} {a.quote && <Source quote={a.quote} onQuote={onQuote} />}</li>
            ))}
          </ul>
        ) : <p className="text-sm">Nezaznamenány.</p>}
      </Card>
      <Card className="border-adverse-border bg-adverse-bg p-3">
        <h2 className="mb-1 flex items-center gap-2 font-bold text-adverse"><IconWarning /> Nežádoucí účinky léků</h2>
        {data.adverse_effects.length ? (
          <ul className="space-y-1 text-sm">
            {data.adverse_effects.map((a, i) => <li key={i}><strong>{a.drug}</strong> – {a.effect} {a.quote && <Source quote={a.quote} onQuote={onQuote} />}</li>)}
          </ul>
        ) : <p className="text-sm">Nezaznamenány.</p>}
      </Card>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={monitoredOnly} onChange={(e) => onToggleMonitored(e.target.checked)} />
        Jen sledované kategorie
      </label>
      {phases.map((ph) => (
        <Card key={ph.phase} className="p-3" data-testid={`phase-${ph.phase}`}>
          <h2 className="mb-2 text-lg font-bold text-primary">{ph.label}</h2>
          <div className="space-y-2">
            {ph.groups.map((g) => (
              <div key={g.category}>
                <h3 className="text-sm font-bold">{g.label}</h3>
                {g.notRecorded ? <p className="text-sm text-ink-muted">nezaznamenáno</p> : (
                  <ul className="divide-y divide-surface-border text-sm">
                    {g.items.map((m) => (
                      <li key={m.id} className="flex flex-wrap items-baseline gap-x-3 py-1">
                        <strong>{m.name}</strong>
                        {m.dose && <span>{m.dose}</span>}
                        {m.day != null && <span className="text-ink-muted">{dayLabel(m.day)}</span>}
                        {m.atc && <span className="text-xs text-ink-muted">ATC {m.atc}{m.atc_is_guess ? " (odhad)" : ""}</span>}
                        <Source quote={m.quote} onQuote={onQuote} />
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            ))}
          </div>
        </Card>
      ))}
    </div>
  );
}
