import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ComplicationsTable, type ReviewHandlers } from "@/components/ComplicationsTable";
import { Timeline } from "@/components/Timeline";
import { buildTimelineRows } from "@/core/domain/timeline";
import { comp, day, response } from "./fixtures";

const handlers = (canReview: boolean): ReviewHandlers & { calls: string[] } => {
  const calls: string[] = [];
  return {
    calls,
    canReview,
    onConfirm: (c) => calls.push(`confirm:${c.id}`),
    onReject: (c) => calls.push(`reject:${c.id}`),
    onRegrade: (c) => calls.push(`regrade:${c.id}`),
    onHistory: (c) => calls.push(`history:${c.id}`),
    onUndo: (c) => calls.push(`undo:${c.id}`),
  };
};

describe("ComplicationsTable", () => {
  it("renders red and yellow rows with exact quotes and texts", () => {
    const data = response({
      complications: [comp(), comp({ id: "an-1.C2", day: 7, status: "ai_suspected", certainty: "suspected", grade: null, grade_candidates: ["IIIa", "IIIb"] })],
    });
    render(<ComplicationsTable data={data} {...handlers(true)} onQuoteClick={() => {}} />);
    const table = screen.getByTestId("complications-table");
    const rows = within(table).getAllByTestId("complication-row");
    expect(rows.map((r) => r.dataset.tone)).toEqual(["certain", "suspected"]);
    expect(within(rows[0]).getByText("„Od noci nauzea, 2x zvracela“")).toBeInTheDocument();
    expect(within(rows[0]).getByTestId("grade-cell")).toHaveTextContent("I");
    expect(within(rows[1]).getByTestId("grade-cell")).toHaveTextContent("Suspektní komplikace (IIIa/IIIb)");
    expect(within(rows[0]).queryByText("Potvrdit")).toBeNull(); // only yellow rows
    expect(within(rows[1]).getByText("Potvrdit")).toBeInTheDocument();
  });

  it("calls handlers and hides review actions for non-doctors", async () => {
    const h = handlers(true);
    const data = response({ complications: [comp({ status: "ai_suspected", certainty: "suspected", grade: null, grade_candidates: ["II"] })] });
    const { unmount } = render(<ComplicationsTable data={data} {...h} onQuoteClick={() => {}} />);
    await userEvent.click(within(screen.getByTestId("complications-table")).getByText("Potvrdit"));
    expect(h.calls).toEqual(["confirm:an-1.C1"]);
    unmount();
    render(<ComplicationsTable data={data} {...handlers(false)} onQuoteClick={() => {}} />);
    expect(within(screen.getByTestId("complications-table")).queryByText("Potvrdit")).toBeNull();
  });

  it("quote click opens the day", async () => {
    const clicked: string[] = [];
    render(<ComplicationsTable data={response()} {...handlers(true)} onQuoteClick={(q) => clicked.push(q.citation_id)} />);
    await userEvent.click(within(screen.getByTestId("complications-table")).getAllByTestId("quote-intervention")[0]);
    expect(clicked).toEqual(["cit-2"]);
  });

  it("empty states: green only when the analysis is done", () => {
    const { rerender } = render(<ComplicationsTable data={response({ complications: [], overall_grade: { tone: "none", grade: null, suspected_grade: null } })} {...handlers(true)} onQuoteClick={() => {}} />);
    expect(screen.getByTestId("no-complications")).toHaveTextContent("Bez komplikací");
    rerender(<ComplicationsTable data={response({ complications: [], analysis: { ...response().analysis, state: "none" } })} {...handlers(true)} onQuoteClick={() => {}} onStartAnalysis={() => {}} />);
    expect(screen.queryByTestId("no-complications")).toBeNull();
    expect(screen.getByTestId("analysis-unavailable")).toHaveTextContent("Analýza nedostupná");
    rerender(<ComplicationsTable data={response({ complications: [], analysis: { ...response().analysis, state: "running" } })} {...handlers(true)} onQuoteClick={() => {}} />);
    expect(screen.getByRole("status")).toHaveTextContent("AI analýza probíhá…");
    rerender(<ComplicationsTable data={response({ complications: [], analysis: { ...response().analysis, state: "failed", error: "x" } })} {...handlers(true)} onQuoteClick={() => {}} onStartAnalysis={() => {}} />);
    expect(screen.getByTestId("analysis-failed")).toHaveTextContent("Spustit znovu");
  });

  it("rejected proposals are collapsed under the table", async () => {
    render(<ComplicationsTable data={response({ rejected: [comp({ id: "an-1.C9", status: "rejected" })] })} {...handlers(true)} onQuoteClick={() => {}} />);
    expect(screen.queryByTestId("rejected-list")).toBeNull();
    await userEvent.click(screen.getByText("Zamítnuté návrhy (1)"));
    expect(screen.getByTestId("rejected-list")).toBeInTheDocument();
  });
});

describe("Timeline", () => {
  const days = [day(-2, { is_admission: true }), day(0, { is_operation: true }), ...[1, 2, 3, 4, 5, 6, 7, 8, 9].map((d) => day(d)),
    day(10, { complication_tone: "certain", complication_quote: "febrilie" }), day(11), day(12), day(13, { is_discharge: true })];

  it("orders newest first, highlights complication days and collapses quiet days", async () => {
    const toggled: string[] = [];
    render(<Timeline rows={buildTimelineRows(days, new Set())} openDay={null} onToggleDay={() => {}} onToggleGroup={(k) => toggled.push(k)} renderDay={() => null} />);
    const shown = screen.getAllByTestId("timeline-day").map((e) => Number(e.dataset.day));
    expect(shown).toEqual([13, 11, 10, 9, 0, -2]); // D+12 is not a neighbour -> collapsed
    expect(screen.getAllByTestId("timeline-day").find((e) => e.dataset.day === "10")).toHaveAttribute("data-tone", "certain");
    expect(screen.getByText("Komplikace")).toBeInTheDocument();
    await userEvent.click(screen.getByText("… 8 dní bez komplikací (D+1 až D+8)"));
    expect(toggled).toEqual(["gap:1:8"]);
  });

  it("renders the open day content", () => {
    render(<Timeline rows={buildTimelineRows(days, new Set())} openDay={10} onToggleDay={() => {}} onToggleGroup={() => {}} renderDay={(d) => <p>obsah dne {d}</p>} />);
    expect(screen.getByText("obsah dne 10")).toBeInTheDocument();
  });
});
