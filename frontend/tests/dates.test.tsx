import { render, screen, within } from "@testing-library/react";
import { ComplicationsTable } from "@/components/ComplicationsTable";
import { DayFormatProvider } from "@/hooks/dates";
import { response } from "./fixtures";

const handlers = {
  canReview: false, onConfirm: () => {}, onReject: () => {}, onRegrade: () => {}, onHistory: () => {}, onUndo: () => {},
};

describe("dates in the UI", () => {
  it("shows the calendar date of the complication day when the operation date is known", () => {
    render(
      <DayFormatProvider opDate="2025-03-12">
        <ComplicationsTable data={response()} {...handlers} onQuoteClick={() => {}} />
      </DayFormatProvider>,
    );
    const row = within(screen.getByTestId("complications-table")).getAllByTestId("complication-row")[0];
    expect(within(row).getByText("17. 3. 2025")).toHaveAttribute("title", "D+5 – 5. den po operaci");
    expect(within(row).queryByText("D+5")).toBeNull();
    expect(within(row).getAllByTestId("quote-complication")[0]).toHaveAttribute("title", "INP.Epikriza 17. 3. 2025 05:43");
  });

  it("falls back to D±N without the operation date", () => {
    render(<ComplicationsTable data={response()} {...handlers} onQuoteClick={() => {}} />);
    const row = within(screen.getByTestId("complications-table")).getAllByTestId("complication-row")[0];
    expect(within(row).getByText("D+5")).toBeInTheDocument();
  });
});
