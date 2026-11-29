import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ComplicationsTable, type ReviewHandlers } from "@/components/ComplicationsTable";
import { Timeline } from "@/components/Timeline";
import { DocumentText } from "@/components/DocumentText";
import { DayPanel } from "@/components/DayPanel";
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
    expect(within(table).queryByText(/přesná citace/)).toBeNull();
    const rows = within(table).getAllByTestId("complication-row");
    expect(rows.map((r) => r.dataset.tone)).toEqual(["certain", "suspected"]);
    expect(within(rows[0]).getByText("Od noci nauzea, 2x zvracela")).toBeInTheDocument(); // no quotation marks in the table
    expect(within(rows[0]).getByTestId("grade-cell").textContent).toBe("I"); // only the grade, no icons
    expect(within(rows[0]).getByTestId("grade-cell").querySelector("svg")).toBeNull();
    expect(within(rows[1]).getByTestId("grade-cell").textContent).toBe("susp. IIIa/IIIb");
    // confirmation checkbox in the last column, for every complication
    expect(within(rows[0]).getByRole("checkbox", { name: "Potvrdit komplikaci" })).not.toBeChecked();
    expect(within(rows[1]).getByRole("checkbox", { name: "Potvrdit komplikaci" })).not.toBeChecked();
    // rejecting is a checkbox next to confirming, for every complication – not a button nor in the ⋯ menu
    expect(within(rows[0]).getByRole("checkbox", { name: "Zamítnout komplikaci" })).not.toBeChecked();
    expect(within(rows[1]).getByRole("checkbox", { name: "Zamítnout komplikaci" })).not.toBeChecked();
    expect(within(table).queryByRole("button", { name: "Zamítnout" })).toBeNull();
  });

  it("a complication cited on several days has one row per day with that day's citations", () => {
    const later = { citation_id: "cit-9", text: "CT drenáž abscesu", document_id: "doc-2", document_type: "INP.Epikriza", day: 8, relative_time: "D+8 09:00", start: 0, end: 17 };
    const c = comp();
    render(<ComplicationsTable data={response({ complications: [{ ...c, intervention_quotes: [...c.intervention_quotes, later] }] })} {...handlers(true)} onQuoteClick={() => {}} />);
    const table = screen.getByTestId("complications-table");
    const first = within(table).getByTestId("complication-row");
    const second = within(table).getByTestId("complication-day-row");
    expect([first.dataset.day, second.dataset.day]).toEqual(["5", "8"]);
    expect(within(first).getAllByTestId("quote-complication").map((b) => b.textContent)).toEqual(["Od noci nauzea, 2x zvracela", "opětovně zavedena NGS"]);
    expect(within(second).getAllByTestId("quote-complication").map((b) => b.textContent)).toEqual(["CT drenáž abscesu"]);
    // grade and confirmation once for the whole complication
    expect(within(table).getAllByTestId("grade-cell")).toHaveLength(1);
    expect(within(table).getAllByRole("checkbox", { name: "Potvrdit komplikaci" })).toHaveLength(1);
  });

  it("a confirmation revoked by a citation change asks to confirm again", () => {
    render(<ComplicationsTable data={response({ complications: [comp({ status: "ai_certain", confirmation_revoked: true })] })} {...handlers(true)} onQuoteClick={() => {}} />);
    const row = within(screen.getByTestId("complications-table")).getByTestId("complication-row");
    expect(within(row).getByTestId("confirmation-revoked")).toHaveTextContent("potvrďte znovu");
    expect(within(row).getByRole("checkbox", { name: "Potvrdit komplikaci" })).not.toBeChecked();
  });

  it("reject checkbox calls the reject handler; the ⋯ menu has no Zamítnout", async () => {
    const h = handlers(true);
    render(<ComplicationsTable data={response({ complications: [comp()] })} {...h} onQuoteClick={() => {}} />);
    const row = within(screen.getByTestId("complications-table")).getByTestId("complication-row");
    await userEvent.click(within(row).getByRole("button", { name: "Další akce" }));
    expect(screen.queryByRole("menuitem", { name: "Zamítnout" })).toBeNull();
    await userEvent.click(within(row).getByRole("checkbox", { name: "Zamítnout komplikaci" }));
    expect(h.calls).toEqual(["reject:an-1.C1"]);
  });

  it("calls handlers and hides review actions for non-doctors", async () => {
    const h = handlers(true);
    const data = response({ complications: [comp({ status: "ai_suspected", certainty: "suspected", grade: null, grade_candidates: ["II"] })] });
    const { unmount } = render(<ComplicationsTable data={data} {...h} onQuoteClick={() => {}} />);
    await userEvent.click(within(screen.getByTestId("complications-table")).getByRole("checkbox", { name: "Potvrdit komplikaci" }));
    expect(h.calls).toEqual(["confirm:an-1.C1"]);
    unmount();
    render(<ComplicationsTable data={data} {...handlers(false)} onQuoteClick={() => {}} />);
    expect(within(screen.getByTestId("complications-table")).queryByRole("checkbox")).toBeNull();
    expect(within(screen.getByTestId("complications-table")).getByTestId("confirm-cell")).toHaveTextContent("—");
  });

  it("quote click opens the day", async () => {
    const clicked: string[] = [];
    render(<ComplicationsTable data={response()} {...handlers(true)} onQuoteClick={(q) => clicked.push(q.citation_id)} />);
    await userEvent.click(within(screen.getByTestId("complications-table")).getAllByTestId("quote-complication")[1]);
    expect(clicked).toEqual(["cit-2"]);
  });

  it("complications and interventions are one column, each citation once", () => {
    const dup = { citation_id: "cit-3", text: "Od noci nauzea, 2x zvracela", document_id: "doc-1", document_type: "INP.Epikriza", day: 5, relative_time: "D+5 05:43", start: 10, end: 37 };
    const c = comp();
    render(<ComplicationsTable data={response({ complications: [{ ...c, intervention_quotes: [...c.intervention_quotes, dup] }] })} {...handlers(true)} onQuoteClick={() => {}} />);
    const table = screen.getByTestId("complications-table");
    expect(within(table).getByText("Komplikace a jejich intervence")).toBeInTheDocument();
    expect(within(table).queryByText("Intervence")).toBeNull();
    expect(within(table).getAllByTestId("quote-complication").map((b) => b.textContent)).toEqual(["Od noci nauzea, 2x zvracela", "opětovně zavedena NGS"]);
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
    await userEvent.click(screen.getByText("… 8 dní (D+1 až D+8)"));
    expect(toggled).toEqual(["gap:1:8"]);
  });

  it("renders the open day content", () => {
    render(<Timeline rows={buildTimelineRows(days, new Set())} openDay={10} onToggleDay={() => {}} onToggleGroup={() => {}} renderDay={(d) => <p>obsah dne {d}</p>} />);
    expect(screen.getByText("obsah dne 10")).toBeInTheDocument();
  });
});


describe("AnalysisNotes in ComplicationsTable", () => {
  const analysis = (over = {}) => ({ ...response().analysis, confidence_level: "high", ...over });

  it("shows warnings for staff and no confidence label", () => {
    const data = response({ analysis: analysis({ warning_details: [{ code: "ICU_WITHOUT_ORGAN_DYSFUNCTION", severity: "warning" as const, message: "Pobyt na JIP bez doloženého selhání orgánu" }] }) });
    render(<ComplicationsTable data={data} {...handlers(true)} onQuoteClick={() => {}} showAnalysisNotes />);
    expect(screen.getByTestId("analysis-warnings")).toHaveTextContent("Pobyt na JIP bez doloženého selhání orgánu");
    expect(screen.queryByTestId("abstention")).toBeNull();
    expect(screen.queryByText(/jistota/i)).toBeNull();
  });

  it("shows abstention with candidate grades", () => {
    const data = response({ analysis: analysis({ confidence_level: "low", grade: "not_assigned", grade_candidates: ["none", "I", "II"] }) });
    render(<ComplicationsTable data={data} {...handlers(true)} onQuoteClick={() => {}} showAnalysisNotes />);
    expect(screen.getByTestId("abstention")).toHaveTextContent("Stupeň nepřidělen");
    expect(screen.getByTestId("abstention")).toHaveTextContent("bez komplikací / I / II");
  });

  it("is hidden for patients", () => {
    const data = response({ analysis: analysis({ grade: "not_assigned", grade_candidates: ["I", "II"] }) });
    render(<ComplicationsTable data={data} {...handlers(false)} onQuoteClick={() => {}} />);
    expect(screen.queryByTestId("analysis-notes")).toBeNull();
  });
});

describe("Citation feedback and document view", () => {
  it("lets the doctor remove a citation and restore it", async () => {
    const h = handlers(true);
    const calls: string[] = [];
    const data = response({
      complications: [comp({ removed_quotes: [{ citation_id: "cit-9", text: "plánovaná extrakce", document_id: "doc-1", document_type: "INP.Epikriza", day: 5, relative_time: null, start: 1, end: 5 }] })],
    });
    render(<ComplicationsTable data={data} {...h} onQuoteClick={() => {}}
      onRemoveCitation={(c, q) => calls.push(`remove:${c.id}:${q.citation_id}`)}
      onRestoreCitation={(c, q) => calls.push(`restore:${c.id}:${q.citation_id}`)} />);
    const table = screen.getByTestId("complications-table");
    await userEvent.click(within(table).getAllByTestId("remove-citation")[0]);
    expect(calls).toEqual(["remove:an-1.C1:cit-1"]);
    const removed = within(table).getByTestId("removed-quotes");
    expect(removed).toHaveTextContent("Odebrané citace (1)");
    expect(removed).toHaveTextContent("plánovaná extrakce");
    await userEvent.click(within(removed).getByText("Obnovit"));
    expect(calls).toEqual(["remove:an-1.C1:cit-1", "restore:an-1.C1:cit-9"]);
  });

  it("hides citation removal for non-doctors", () => {
    const data = response({ complications: [comp({ removed_quotes: [{ citation_id: "cit-9", text: "x", document_id: "d", document_type: "t", day: 5, relative_time: null, start: 1, end: 2 }] })] });
    render(<ComplicationsTable data={data} {...handlers(false)} onQuoteClick={() => {}} onRemoveCitation={() => {}} />);
    expect(screen.queryByTestId("remove-citation")).toBeNull();
    expect(screen.queryByTestId("removed-quotes")).toBeNull();
  });
});

describe("DocumentText and DayPanel", () => {
  const doc = { id: "doc-1", document_type: "INP.Epikriza", document_type_label: "Epikríza", relative_time: "D+5 05:43", day: 5,
    text: "Od noci nauzea, 2x zvracela, opětovně zavedena NGS.", has_text: true, note: null,
    highlights: [{ start: 0, end: 27, kind: "complication", tone: "certain", citation_id: "cit-1", complication_id: "an-1.C1" }] } as any;

  it("highlights a citation with the original text only", () => {
    render(<DocumentText doc={doc} />);
    const mark = screen.getByTestId("document-text").querySelector("mark")!;
    expect(mark.textContent).toBe("Od noci nauzea, 2x zvracela");
  });

  it("does not repeat the complication box above the documents", () => {
    const detail = { day: 5, documents: [doc], complications: [comp()] } as any;
    render(<DayPanel detail={detail} loading={false} />);
    expect(screen.queryByTestId("complication-card")).toBeNull();
    expect(screen.getByTestId("document-text")).toBeInTheDocument();
  });
});

import { MedicationView } from "@/components/MedicationView";

describe("MedicationView", () => {
  const q = { citation_id: "cit-9", text: "Alergie: PNC - exantém", document_id: "doc-2", document_type: "AMB.Zaznam", day: -3, relative_time: "D-3 12:50", start: 0, end: 22 };
  const data = {
    analysis_state: "done",
    allergies: [{ substance: "PNC", reaction: "exantém", quote: q }],
    adverse_effects: [{ drug: "X", effect: "Y", quote: null }],
    items: [
      { id: "m1", name: "cefazolin", dose: "2 g i.v.", phase: "perioperative", category: "antibiotic", atc: "J01DB04", atc_is_guess: false, source: "text", quote: { ...q, citation_id: "cit-10", text: "ATB profylaxe: cefazolin 2 g i.v." }, day: 0 },
      { id: "med-rx-1", name: "CLEXANE", dose: "0-0-1", phase: "discharge", category: "anticoagulant", atc: "B01AB05", atc_is_guess: false, source: "eRecept", day: 11,
        quote: { ...q, citation_id: "rx-med-1", text: "LekNazev: CLEXANE", document_id: "med-1", document_type: "RCP.Lek", start: 40, end: 57 } },
    ],
  } as any;

  it("opens the source from the drug / allergen name, without the grey citation and without adverse effects", async () => {
    const opened: string[] = [];
    render(<MedicationView data={data} onQuote={(x) => opened.push(x.citation_id)} />);
    expect(screen.queryByText(/Alergie: PNC - exantém/)).toBeNull();
    expect(screen.queryByText(/Nežádoucí účinky/)).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "PNC" }));
    await userEvent.click(screen.getByRole("button", { name: "cefazolin" }));
    expect(opened).toEqual(["cit-9", "cit-10"]);
    // eRecept: the drug name opens the RCP.Lek record, the "eRecept" label is only a label
    await userEvent.click(screen.getByRole("button", { name: "CLEXANE" }));
    expect(opened).toEqual(["cit-9", "cit-10", "rx-med-1"]);
    expect(screen.getByTestId("erecept-label").tagName).toBe("SPAN");

    // eRecept badge is at the end of the row; ATC is not shown at all
    const clexaneRow = screen.getByRole("button", { name: "CLEXANE" }).closest("li")!;
    expect(clexaneRow.textContent?.trim()).toMatch(/^CLEXANE.*eRecept$/);
    expect(within(clexaneRow).queryByTestId("atc-details")).toBeNull();
    expect(screen.queryByText(/ATC/)).toBeNull();
    const cefazolinRow = screen.getByRole("button", { name: "cefazolin" }).closest("li")!;
    expect(cefazolinRow.textContent).not.toContain("J01DB04");
  });
});


describe("Confirmed by physician column", () => {
  it("shows a ticked, disabled checkbox with the mark for a confirmed complication", () => {
    const data = response({ complications: [comp({ status: "confirmed" })] });
    render(<ComplicationsTable data={data} {...handlers(true)} onQuoteClick={() => {}} />);
    const row = within(screen.getByTestId("complications-table")).getByTestId("complication-row");
    const box = within(row).getByRole("checkbox", { name: "Potvrdit komplikaci" });
    expect(box).toBeChecked();
    expect(box).toBeDisabled();
    expect(within(row).getByTestId("confirm-cell")).toHaveTextContent("Potvrzeno");
  });

  it("a confirmed complication with can_undo can be revoked via the checkbox", async () => {
    const h = handlers(true);
    const data = response({ complications: [comp({ status: "confirmed", can_undo: true })] });
    render(<ComplicationsTable data={data} {...h} onQuoteClick={() => {}} />);
    const row = within(screen.getByTestId("complications-table")).getByTestId("complication-row");
    const box = within(row).getByRole("checkbox", { name: "Odvolat potvrzení" });
    expect(box).toBeChecked();
    expect(box).toBeEnabled();
    // after confirmation there is no reject / regrade in the menu
    await userEvent.click(within(row).getByRole("button", { name: "Další akce" }));
    expect(screen.queryByText("Změnit stupeň")).toBeNull();
    expect(screen.queryByText("Zamítnout")).toBeNull();
    expect(screen.getByText("Odvolat potvrzení")).toBeInTheDocument();
    await userEvent.click(screen.getByText("Odvolat potvrzení"));
    expect(h.calls).toEqual(["undo:an-1.C1"]);
  });
});
