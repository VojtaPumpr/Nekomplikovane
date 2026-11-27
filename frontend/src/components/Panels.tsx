import { useState, type ReactNode } from "react";
import type { ConsentItem, EncounterSummary } from "@/core/api/types";
import { formatDate } from "@/core/domain/format";
import { GradeBadge } from "./GradeBadge";
import { IconArrowRight, IconChevron, IconFolder, IconPill } from "./Icons";
import { Card, EmptyState, Modal, Skeleton } from "./ui";

export function MedicationTeaser({ onOpen }: { onOpen: () => void }) {
  return (
    <Card>
      <button type="button" onClick={onOpen} className="flex w-full items-center gap-4 px-4 py-3 text-left hover:bg-surface-muted" data-testid="medication-teaser">
        <span className="text-primary"><IconPill width="1.8em" height="1.8em" /></span>
        <span className="flex-1">
          <span className="block text-lg font-bold text-primary">Farmakoterapie</span>
          <span className="block text-sm text-ink-muted">Předoperační, perioperační a pooperační léčba (chemoterapie, ATB, antiagregancia, antikoagulancia, trombolytika a analgetika), alergie a nežádoucí účinky.</span>
        </span>
        <IconArrowRight />
      </button>
    </Card>
  );
}

export function ConsentsModal({ consents, loading, onClose }: { consents?: ConsentItem[]; loading: boolean; onClose: () => void }) {
  return (
    <Modal title="Udělené souhlasy" onClose={onClose}>
      {loading ? <Skeleton /> : !consents?.length ? <EmptyState>Žádné záznamy o souhlasech</EmptyState> : (
        <table className="w-full text-sm">
          <thead><tr className="text-left text-ink-muted"><th className="py-1">Název</th><th>Datum</th><th>Stav</th></tr></thead>
          <tbody>
            {consents.map((c) => (
              <tr key={c.id} className="border-t border-surface-border"><td className="py-2">{c.title}</td><td>{formatDate(c.date)}</td><td>{c.status}</td></tr>
            ))}
          </tbody>
        </table>
      )}
    </Modal>
  );
}

export function PreviousEncounters({ encounters, renderEncounter }: { encounters: EncounterSummary[]; renderEncounter: (e: EncounterSummary) => ReactNode }) {
  const [open, setOpen] = useState(false);
  const [openId, setOpenId] = useState<string | null>(null);
  return (
    <Card>
      <button type="button" aria-expanded={open} onClick={() => setOpen((v) => !v)} className="flex w-full items-center gap-3 px-4 py-3 text-left">
        <span className="text-primary"><IconFolder width="1.6em" height="1.6em" /></span>
        <span className="flex-1 text-lg font-bold text-primary">Předchozí hospitalizace ({encounters.length})</span>
        <IconChevron open={open} />
      </button>
      {open && (
        <div className="space-y-2 border-t border-surface-border p-3">
          {encounters.length === 0 && <EmptyState>Žádné předchozí hospitalizace v systému</EmptyState>}
          {encounters.map((e) => (
            <div key={e.id} className="rounded-lg border border-surface-border">
              <button type="button" aria-expanded={openId === e.id} onClick={() => setOpenId(openId === e.id ? null : e.id)}
                className="flex w-full flex-wrap items-center gap-3 px-3 py-2 text-left text-sm">
                <strong>{formatDate(e.period_start)} – {formatDate(e.period_end)}</strong>
                <span className="flex-1 text-ink-muted">{e.reason}</span>
                <GradeBadge grade={e.overall_grade} />
                <IconChevron open={openId === e.id} />
              </button>
              {openId === e.id && <div className="space-y-3 border-t border-surface-border p-3">{renderEncounter(e)}</div>}
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}
