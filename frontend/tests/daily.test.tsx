import { QueryClient } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { DailyRecordCard } from "@/components/DailyRecordCard";
import type { DailyRecord } from "@/core/api/types";
import { MemoryTokenStore } from "@/core/auth/tokenStore";
import { ApiProvider } from "@/hooks/api";
import { DailyRecordSection } from "@/pages/DailyRecordSection";
import { ToastProvider } from "@/pages/toast";

const YESTERDAY = "EPIKRÍZA: 16. 1. 2020\nStav stabilizovaný. Plán: mobilizace, RHB.";

const record = (over: Partial<DailyRecord> = {}): DailyRecord => ({
  encounter_id: "enc-1", date: "2020-01-17", day: 11, simulated: true, text: "",
  draft_updated_at: null, draft_updated_by: null, saved: null, saved_differs: false,
  previous: { text: YESTERDAY, day: 10, date: "2020-01-16", document_id: "doc-10", written_in_app: false },
  analysis_outdated: false, ...over,
});

const noop = () => {};

describe("DailyRecordCard", () => {
  it("shows the day, simulated note and actions for a doctor", async () => {
    const calls: string[] = [];
    render(<DailyRecordCard record={record()} value="" canEdit draftStatus="idle" saving={false}
      onChange={noop} onPasteYesterday={() => calls.push("paste")} onSave={() => calls.push("save")} />);
    expect(screen.getByText("17. 1. 2020 (D+11)")).toBeInTheDocument();
    expect(screen.getByText(/den po poslední epikríze/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Uložit do dokumentace" })).toBeDisabled(); // empty field
    await userEvent.click(screen.getByRole("button", { name: "Vložit včerejší záznam" }));
    expect(calls).toEqual(["paste"]);
    expect(screen.getByText(/epikríza z dokumentace/)).toBeInTheDocument();
  });

  it("is read-only for staff and reports the saved record", () => {
    const rec = record({ text: "Záznam", saved: { document_id: "doc-app-1", text: "Záznam", saved_at: "2026-11-28T19:41:00Z", saved_by: "MUDr. Tereza Malá", version: "2" },
      analysis_outdated: true });
    render(<DailyRecordCard record={rec} value="Záznam" canEdit={false} draftStatus="idle" saving={false}
      onChange={noop} onPasteYesterday={noop} onSave={noop} />);
    expect(screen.getByRole("textbox", { name: "Text dnešního záznamu" })).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Vložit včerejší záznam" })).toBeNull();
    expect(screen.getByTestId("daily-record-saved").textContent).toMatch(/Uloženo do dokumentace .*MUDr\. Tereza Malá \(verze 2\)/);
    expect(screen.getByText(/Analýza komplikací tento záznam ještě nezahrnuje/)).toBeInTheDocument();
  });
});

describe("DailyRecordSection", () => {
  it("pastes yesterday's record, autosaves the draft and saves into the documentation", async () => {
    const calls: { method: string; url: string; body: unknown }[] = [];
    let current = record();
    const fetchImpl = async (input: string, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      const body = init?.body ? JSON.parse(String(init.body)) : null;
      calls.push({ method, url, body });
      const ok = (b: unknown) => new Response(JSON.stringify(b), { status: 200, headers: { "Content-Type": "application/json" } });
      if (url.endsWith("/me")) return ok({ id: "u-doc1", login: "lekar", display_name: "MUDr. Tereza Malá", role: "doctor", patient_id: null });
      if (url.includes("/daily-record") && method === "GET") return ok(current);
      if (url.includes("/visit-note") && method === "PUT") return ok({ encounter_id: "enc-1", date: body.date, text: body.text, updated_at: null, updated_by: null });
      if (url.includes("/daily-record") && method === "POST") {
        current = record({ text: body.text, saved: { document_id: "doc-app-enc-1-20200117", text: body.text, saved_at: "2026-11-28T19:41:00Z", saved_by: "MUDr. Tereza Malá", version: "1" } });
        return ok(current);
      }
      return ok({});
    };
    const tokenStore = new MemoryTokenStore();
    await tokenStore.save("t");
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <ApiProvider tokenStore={tokenStore} queryClient={qc} fetchImpl={fetchImpl}>
        <ToastProvider><DailyRecordSection encounterId="enc-1" /></ToastProvider>
      </ApiProvider>,
    );
    const paste = await screen.findByRole("button", { name: "Vložit včerejší záznam" });
    await userEvent.click(paste);
    const field = screen.getByRole("textbox", { name: "Text dnešního záznamu" }) as HTMLTextAreaElement;
    expect(field.value).toBe(YESTERDAY);
    await userEvent.type(field, " Dnes bez obtíží.");
    await waitFor(() => expect(calls.some((c) => c.method === "PUT" && c.url.includes("/visit-note"))).toBe(true), { timeout: 3000 });
    const put = calls.filter((c) => c.method === "PUT").at(-1)!;
    expect(put.body).toEqual({ date: "2020-01-17", text: `${YESTERDAY} Dnes bez obtíží.` });

    await userEvent.click(screen.getByRole("button", { name: "Uložit do dokumentace" }));
    await waitFor(() => expect(screen.getByTestId("daily-record-saved")).toBeInTheDocument());
    const post = calls.find((c) => c.method === "POST")!;
    expect(post.url).toContain("/encounters/enc-1/daily-record");
    expect(post.body).toEqual({ text: `${YESTERDAY} Dnes bez obtíží.`, date: "2020-01-17" });
    expect(await screen.findByText("Dnešní záznam uložen do dokumentace")).toBeInTheDocument();
  });
});
