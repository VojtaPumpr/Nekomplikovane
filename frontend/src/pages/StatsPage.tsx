import { useState } from "react";
import { Navigate } from "react-router-dom";
import { CdcDistributionTable, IndicatorLegend, IndicatorTable } from "@/components/IndicatorTable";
import { Button, Card, ErrorState, Skeleton } from "@/components/ui";
import type { StatsGroupBy } from "@/core/api/types";
import { GROUP_BY_LABELS, canSeeStats, indicatorCsv } from "@/core/domain/stats";
import { useAuth } from "@/hooks/api";
import { usePancreasStats } from "@/hooks/queries";

function downloadCsv(name: string, content: string) {
  // BOM so that Excel opens the Czech characters correctly
  const blob = new Blob(["﻿", content], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}

/** Management dashboard: VUK_CHI_003_21 "Porovnání výstupů dle oddělení" (documentation/statistiky_vedeni.md). */
export function StatsPage() {
  const { user } = useAuth();
  const [groupBy, setGroupBy] = useState<StatsGroupBy>("department");
  const [yearFrom, setYearFrom] = useState<number | null>(null);
  const [yearTo, setYearTo] = useState<number | null>(null);
  const allowed = canSeeStats(user?.role);
  const q = usePancreasStats({ group_by: groupBy, year_from: yearFrom, year_to: yearTo }, allowed);
  if (!allowed) return <Navigate to="/" replace />;

  const t = q.data;
  const years = t?.period.available_years ?? [];
  const yearSelect = (label: string, value: number | null, onChange: (v: number | null) => void) => (
    <label className="flex items-center gap-2 text-sm">
      {label}
      <select className="rounded-lg border border-surface-border bg-surface px-2 py-1" value={value ?? ""}
        onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null)}>
        <option value="">vše</option>
        {years.map((y) => <option key={y} value={y}>{y}</option>)}
      </select>
    </label>
  );

  return (
    <div className="mx-auto max-w-[100rem] space-y-3">
      <Card className="p-4">
        <p className="text-xs font-semibold uppercase tracking-wide text-ink-muted">Statistiky pro vedení · {t?.indicator_code ?? "VUK_CHI_003_21"}</p>
        <h1 className="text-xl font-bold text-primary">90denní mortalita pacientů po resekčním výkonu na pankreatu</h1>
        <div className="mt-3 flex flex-wrap items-center gap-4">
          <div role="radiogroup" aria-label="Seskupit podle" className="inline-flex overflow-hidden rounded-lg border border-surface-border">
            {(Object.entries(GROUP_BY_LABELS) as [StatsGroupBy, string][]).map(([v, label]) => (
              <button key={v} type="button" role="radio" aria-checked={groupBy === v} onClick={() => setGroupBy(v)}
                className={`px-3 py-1.5 text-sm font-semibold ${groupBy === v ? "bg-primary text-primary-contrast" : "bg-surface text-primary hover:bg-surface-muted"}`}>
                {label}
              </button>
            ))}
          </div>
          {yearSelect("Rok od", yearFrom, setYearFrom)}
          {yearSelect("Rok do", yearTo, setYearTo)}
          <Button disabled={!t} onClick={() => t && downloadCsv(`${t.indicator_code}_${t.group_by}.csv`, indicatorCsv(t))}>
            Export CSV
          </Button>
          {q.isFetching && t && <span className="text-sm text-ink-muted">Přepočítávám…</span>}
        </div>
      </Card>

      {q.isLoading && <Card><Skeleton lines={6} label="Počítám ukazatele…" /></Card>}
      {q.isError && <Card><ErrorState message={(q.error as Error)?.message} onRetry={() => q.refetch()} /></Card>}
      {t && (
        <>
          <Card className="space-y-4 p-4">
            <h2 className="text-center text-2xl font-normal">{t.title}</h2>
            {t.group_by === "department" && t.rows.some((r) => r.children.length > 0) && (
              <p className="text-center text-sm text-ink-muted">Kliknutím na název oddělení zobrazíte výsledky jednotlivých lékařů (operatérů).</p>
            )}
            {t.total.n === 0 ? (
              <p className="text-center text-ink-muted">Ve zvoleném období není žádná resekce pankreatu.</p>
            ) : (
              <IndicatorTable table={t} />
            )}
            <IndicatorLegend table={t} />
          </Card>
          {t.total.n > 0 && <CdcDistributionTable rows={t.cdc_distribution} />}
        </>
      )}
    </div>
  );
}
