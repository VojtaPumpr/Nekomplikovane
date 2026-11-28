import { Fragment, useState } from "react";
import type { CdcDistribution, IndicatorTable as Table, StatsCell, StatsRow } from "@/core/api/types";
import { SIGNAL_LABELS, columnGroups, tableRows } from "@/core/domain/stats";
import { Card } from "./ui";

const SIGNAL_CLASS = {
  red: "bg-complication-certain-bg text-complication-certain",
  orange: "bg-complication-suspected-bg text-complication-suspected",
  green: "bg-no-complication-bg text-no-complication",
} as const;

const ROW_CLASS: Record<StatsRow["kind"], string> = {
  reference: "bg-stats-reference-bg font-semibold text-stats-reference",
  group: "bg-surface",
  subgroup: "bg-surface-muted text-sm",
  total: "bg-stats-total font-semibold",
};

const LABEL_CLASS: Record<StatsRow["kind"], string> = {
  reference: "bg-stats-reference-bg text-stats-reference",
  group: "bg-stats-group",
  subgroup: "bg-surface-muted pl-8 font-semibold",
  total: "bg-stats-total",
};

function Cell({ cell, emphasize }: { cell: StatsCell | undefined; emphasize: boolean }) {
  if (!cell) return <td className="border-b border-surface-border px-3 py-2 text-center">-</td>;
  const sig = cell.signal ? SIGNAL_CLASS[cell.signal] : "";
  const title = [cell.signal ? SIGNAL_LABELS[cell.signal] : null, cell.note].filter(Boolean).join(" · ") || undefined;
  return (
    <td title={title} data-signal={cell.signal ?? undefined}
      className={`whitespace-nowrap border-b border-surface-border px-3 py-2 text-center tabular-nums ${emphasize ? "font-bold" : ""} ${sig}`}>
      {cell.text}
      {cell.note && <span aria-hidden className="ml-0.5 align-super text-[0.65rem]">*</span>}
    </td>
  );
}

/** The table "Porovnání výstupů dle oddělení" – same columns and formatting as the KZP portal. */
export function IndicatorTable({ table }: { table: Table }) {
  const groups = columnGroups(table);
  const [open, setOpen] = useState<Set<string>>(new Set());
  const toggleRow = (label: string) =>
    setOpen((s) => { const n = new Set(s); if (n.has(label)) n.delete(label); else n.add(label); return n; });
  return (
    <div className="overflow-x-auto rounded-lg border border-surface-border">
      <table className="min-w-full border-collapse text-sm" aria-label={table.title}>
        <thead>
          <tr className="bg-stats-header text-stats-header-ink">
            <th rowSpan={2} className="sticky left-0 z-10 min-w-56 border-r-2 border-surface-border bg-stats-header px-3 py-2 text-left">
              <span className="sr-only">Skupina</span>
            </th>
            {groups.map((g, i) => (
              <th key={`${g.group}-${i}`} colSpan={g.span} className="border-b border-l border-white/40 px-3 py-1 text-xs font-semibold uppercase tracking-wide">
                {g.group}
              </th>
            ))}
          </tr>
          <tr className="bg-stats-header text-stats-header-ink">
            {table.columns.map((c) => (
              <th key={c.key} scope="col" className="min-w-28 border-l border-white/40 px-3 py-2 text-center font-bold leading-tight">
                {c.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {tableRows(table).map((r) => {
            const kids = r.children ?? [];
            const isOpen = open.has(r.label);
            const row = (x: StatsRow, toggle: boolean) => (
              <tr key={`${x.kind}-${x.label}`} className={ROW_CLASS[x.kind]} data-kind={x.kind}>
                <th scope="row" className={`sticky left-0 z-10 border-b border-r-2 border-surface-border px-3 py-2 text-left font-bold ${LABEL_CLASS[x.kind]}`}>
                  {toggle ? (
                    <button type="button" aria-expanded={isOpen} onClick={() => toggleRow(x.label)}
                      title={isOpen ? "Skrýt lékaře" : "Zobrazit lékaře (operatéry) oddělení"}
                      className="flex items-center gap-1 text-left font-bold underline decoration-dotted underline-offset-2">
                      <span aria-hidden className="inline-block w-3">{isOpen ? "▾" : "▸"}</span>{x.label}
                    </button>
                  ) : x.label}
                </th>
                {table.columns.map((c) => <Cell key={c.key} cell={x.cells[c.key]} emphasize={c.key === "std_mortality_90"} />)}
              </tr>
            );
            return (
              <Fragment key={`${r.kind}-${r.label}`}>
                {row(r, kids.length > 0)}
                {isOpen && kids.map((k) => row(k, false))}
              </Fragment>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function IndicatorLegend({ table }: { table: Table }) {
  return (
    <div className="space-y-3 text-sm">
      <div>
        <h3 className="font-bold">Legenda:</h3>
        <ul>
          {table.legend.map((l) => <li key={l.abbr}><b>{l.abbr}</b> – {l.text}</li>)}
        </ul>
      </div>
      <div className="flex flex-wrap gap-2" aria-label="Barvy standardizované mortality">
        {(["green", "orange", "red"] as const).map((s) => (
          <span key={s} className={`rounded px-2 py-1 text-xs ${SIGNAL_CLASS[s]}`}>{SIGNAL_LABELS[s]}</span>
        ))}
      </div>
      <ul className="list-disc space-y-1 pl-5 text-ink-muted">
        {table.notes.map((n) => <li key={n}>{n}</li>)}
      </ul>
      <p className="text-xs text-ink-muted">
        Ukazatel {table.indicator_code} – {table.indicator_title}. Definice a referenční hodnoty:{" "}
        <a className="underline" href={table.source_url} target="_blank" rel="noreferrer">Portál ukazatelů kvality KZP</a>.
        Hodnoty označené * mají poznámku (podržte kurzor nad buňkou).
      </p>
    </div>
  );
}

const CDC_ORDER = ["0", "I", "II", "IIIa", "IIIb", "IVa", "IVb", "V"];

/** Our addition: highest Clavien–Dindo grade per hospitalization after physician review. */
export function CdcDistributionTable({ rows }: { rows: CdcDistribution[] }) {
  return (
    <Card className="p-4">
      <h2 className="mb-1 text-lg font-bold text-primary">Komplikace podle Clavien–Dindo</h2>
      <p className="mb-3 text-sm text-ink-muted">
        Nejvyšší jistá nebo lékařem potvrzená komplikace za hospitalizaci (výstup aplikace, mimo tabulku KZP).
      </p>
      <div className="overflow-x-auto">
        <table className="min-w-full border-collapse text-sm">
          <thead>
            <tr className="border-b-2 border-surface-border text-left">
              <th className="px-3 py-2">Skupina</th>
              <th className="px-3 py-2 text-center">Případů</th>
              {CDC_ORDER.map((g) => <th key={g} className="px-3 py-2 text-center">{g === "0" ? "Bez komplikací" : g}</th>)}
              <th className="px-3 py-2 text-center">Čeká na revizi</th>
              <th className="px-3 py-2 text-center">Bez analýzy</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={r.label} className={`border-b border-surface-border ${i === rows.length - 1 ? "font-semibold" : ""}`}>
                <th scope="row" className="px-3 py-2 text-left">{r.label}</th>
                <td className="px-3 py-2 text-center tabular-nums">{r.n}</td>
                {CDC_ORDER.map((g) => <td key={g} className="px-3 py-2 text-center tabular-nums">{r.counts[g] ?? 0}</td>)}
                <td className="px-3 py-2 text-center tabular-nums">{r.pending_review}</td>
                <td className="px-3 py-2 text-center tabular-nums">{r.not_analysed}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}
