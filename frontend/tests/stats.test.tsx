import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { CdcDistributionTable, IndicatorLegend, IndicatorTable } from "@/components/IndicatorTable";
import type { IndicatorTable as Table, StatsCell, StatsRow } from "@/core/api/types";
import { canSeePatients, canSeeStats, columnGroups, indicatorCsv } from "@/core/domain/stats";

const cell = (text: string, extra: Partial<StatsCell> = {}): StatsCell => ({ text, value: null, count: null, signal: null, note: null, ...extra });

const row = (label: string, kind: StatsRow["kind"], std: StatsCell, cases: string, children: StatsRow[] = []): StatsRow => ({
  label, kind, n: Number(cases), children,
  cells: { cases: cell(cases), std_mortality_90: std, ci_90: cell("5,10 %; 7,41 %"), TPD: cell("6,94 %") },
});

const table: Table = {
  indicator_code: "VUK_CHI_003_21",
  indicator_title: "90denní mortalita pacientů po resekčním výkonu na pankreatu",
  source_url: "https://puk.kancelarzp.cz/",
  title: "Porovnání výstupů dle oddělení",
  group_by: "department",
  period: { year_from: null, year_to: null, available_years: [2020] },
  columns: [
    { key: "cases", label: "Počet případů", group: "Výsledky" },
    { key: "std_mortality_90", label: "Standardizovaná 90denní mortalita", group: "Výsledky" },
    { key: "ci_90", label: "Interval spolehlivosti", group: "Výsledky" },
    { key: "TPD", label: "TPD", group: "Výkony" },
  ],
  reference: { label: "Referenční hodnoty ČR (2022–2024)", kind: "reference", n: 2334, children: [],
    cells: { cases: cell("2334"), std_mortality_90: cell("6,64 %"), ci_90: cell("-"), TPD: cell("-") } },
  rows: [
    row("Chirurgická klinika", "group", cell("6,25 %", { signal: "orange" }), "40", [
      row("MUDr. Jan Novák", "subgroup", cell("5,00 %", { signal: "orange" }), "30"),
      row("MUDr. Eva Malá", "subgroup", cell("9,00 %", { signal: "orange" }), "10"),
    ]),
    row("Chirurgie B", "group", cell("12,00 %", { signal: "red", note: "malý počet případů" }), "4"),
  ],
  total: row("Nemocnice celkem", "total", cell("7,00 %", { signal: "green" }), "44"),
  notes: ["Standardizace věkem a pohlavím."],
  legend: [{ abbr: "TPD", text: "Totální pankreatoduodenektomie" }],
  cdc_distribution: [{ label: "Nemocnice celkem", n: 44, counts: { "0": 30, I: 10, V: 1 }, pending_review: 2, not_analysed: 1 }],
  model: { fitted: true, deaths_90: 3, deaths_hospital: 2, alpha_90: 0.07, alpha_hospital: 0.05 },
};

describe("stats domain", () => {
  it("restricts access by role", () => {
    expect(canSeeStats("management")).toBe(true);
    expect(canSeeStats("admin")).toBe(true);
    expect(canSeeStats("doctor")).toBe(false);
    expect(canSeePatients("management")).toBe(false);
    expect(canSeePatients("doctor")).toBe(true);
  });
  it("exports the same strings as CSV", () => {
    const csv = indicatorCsv(table).split("\n");
    expect(csv[0]).toBe(";Počet případů;Standardizovaná 90denní mortalita;Interval spolehlivosti;TPD");
    expect(csv[1]).toBe("Referenční hodnoty ČR (2022–2024);2334;6,64 %;-;-");
    expect(csv[3]).toBe('  – MUDr. Jan Novák;30;5,00 %;"5,10 %; 7,41 %";6,94 %');
    expect(csv[6]).toBe('Nemocnice celkem;44;7,00 %;"5,10 %; 7,41 %";6,94 %');
  });
  it("groups header columns", () => {
    expect(columnGroups(table)).toEqual([{ group: "Výsledky", span: 3 }, { group: "Výkony", span: 1 }]);
  });
});

describe("IndicatorTable", () => {
  it("expands a department into its surgeons", async () => {
    render(<IndicatorTable table={table} />);
    const t = screen.getByRole("table", { name: "Porovnání výstupů dle oddělení" });
    const toggle = within(t).getByRole("button", { name: /Chirurgická klinika/ });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(within(t).queryByText("MUDr. Jan Novák")).toBeNull();
    await userEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    const kinds = within(t).getAllByRole("row").slice(2).map((r) => r.dataset.kind);
    expect(kinds).toEqual(["reference", "group", "subgroup", "subgroup", "group", "total"]);
    expect(within(t).getByText("MUDr. Jan Novák")).toBeInTheDocument();
    await userEvent.click(toggle);
    expect(within(t).queryByText("MUDr. Jan Novák")).toBeNull();
  });

  it("renders reference, departments and total with traffic lights", () => {
    render(<IndicatorTable table={table} />);
    const t = screen.getByRole("table", { name: "Porovnání výstupů dle oddělení" });
    const rows = within(t).getAllByRole("row").slice(2);
    expect(rows.map((r) => r.dataset.kind)).toEqual(["reference", "group", "group", "total"]);
    expect(within(rows[0]).getByText("6,64 %")).toBeInTheDocument();
    expect(within(rows[2]).getByText("12,00 %").closest("td")?.dataset.signal).toBe("red");
    expect(within(rows[2]).getByText("12,00 %").closest("td")?.title).toContain("malý počet případů");
    expect(within(t).getByRole("columnheader", { name: "Standardizovaná 90denní mortalita" })).toBeInTheDocument();
  });
  it("shows legend, notes and the Clavien–Dindo block", () => {
    render(<><IndicatorLegend table={table} /><CdcDistributionTable rows={table.cdc_distribution} /></>);
    expect(screen.getByText("Standardizace věkem a pohlavím.")).toBeInTheDocument();
    expect(screen.getByText(/Totální pankreatoduodenektomie/)).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Čeká na revizi" })).toBeInTheDocument();
  });
});
