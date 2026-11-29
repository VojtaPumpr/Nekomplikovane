import { QueryClient } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { MemoryTokenStore } from "@/core/auth/tokenStore";
import { ApiProvider } from "@/hooks/api";
import { PatientPage } from "@/pages/PatientPage";
import { ToastProvider } from "@/pages/toast";

const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });

const patient = {
  id: "pat-01", name: "Jana Nováková", birth_date: "1970-01-01", death_date: null, age: 55,
  gender: "female", rc: "995101/0001", phone: null, case_ids: ["SYN-0001"], is_favorite: false,
  admission_reason: "ZN hlavy slinivky", current_encounter_id: "enc-1", room: null, ward: null,
  room_number: null, latest_plan: null, latest_epikriza_day: null,
  overall_grade: { tone: "none", grade: null, suspected_grade: null }, allergies: [],
};

const complications = {
  encounter_id: "enc-1",
  analysis: { state: "none", analysis_id: null, job_id: null, error: null, created_at: null, model: null, prompt: null, grade: null, confidence_level: null, grade_candidates: [], warnings: [] },
  overall_grade: { tone: "none", grade: null, suspected_grade: null },
  complications: [],
  rejected: [],
};

const timeline = {
  encounter_id: "enc-1", admission_day: 0, operation_day: null, discharge_day: null,
  period_start: "2020-01-06T08:00:00", period_end: null, days: [], op_date: null,
};

const today = {
  encounter_id: "enc-1", date: "2020-01-17", day: 11, simulated: true, text: "",
  draft_updated_at: null, draft_updated_by: null, saved: null, saved_differs: false,
  previous: { text: "Včerejší záznam", day: 10, date: "2020-01-16", document_id: "doc-10", written_in_app: false },
  analysis_outdated: false,
};

describe("Režim vizity on the web", () => {
  it("is a button after Farmakoterapie and only then opens today's record", async () => {
    const calls: string[] = [];
    const fetchImpl = async (input: string, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      calls.push(`${method} ${url}`);
      if (url.endsWith("/me")) return json({ id: "u1", login: "lekar", display_name: "MUDr. Tereza Malá", role: "doctor", patient_id: null });
      if (url.endsWith("/patients/pat-01/encounters")) return json([]);
      if (url.endsWith("/patients/pat-01")) return json(patient);
      if (url.includes("/encounters/enc-1/complications")) return json(complications);
      if (url.includes("/encounters/enc-1/timeline")) return json(timeline);
      if (url.includes("/encounters/enc-1/daily-record")) return json(today);
      if (url.includes("/encounters/enc-1/visit-note")) return json({ encounter_id: "enc-1", date: "2020-01-17", text: "", updated_at: null, updated_by: null });
      return json({});
    };
    const tokenStore = new MemoryTokenStore();
    await tokenStore.save("t");
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <ApiProvider tokenStore={tokenStore} queryClient={qc} fetchImpl={fetchImpl}>
        <ToastProvider>
          <MemoryRouter initialEntries={["/patients/pat-01"]}>
            <Routes><Route path="/patients/:patientId" element={<PatientPage />} /></Routes>
          </MemoryRouter>
        </ToastProvider>
      </ApiProvider>,
    );

    const visitButton = await screen.findByRole("button", { name: /Režim vizity/ });
    expect(await screen.findByText(/\(6\. 1\. 2020 – dosud\)/)).toBeInTheDocument();
    const teaser = screen.getByTestId("medication-teaser");
    expect(teaser.compareDocumentPosition(visitButton) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(visitButton).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("textbox", { name: "Text dnešního záznamu" })).toBeNull();
    expect(screen.queryByText(/přesná citace/)).toBeNull();
    expect(screen.queryByText(/příjem:/)).toBeNull();
    const teaserText = teaser.textContent ?? "";
    expect(teaserText).toContain("Farmakoterapie");
    expect(teaserText).not.toContain("Předoperační");

    await userEvent.click(visitButton);
    expect(await screen.findByRole("textbox", { name: "Text dnešního záznamu" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Vložit včerejší záznam" })).toBeInTheDocument();
    expect(visitButton).toHaveAttribute("aria-expanded", "true");
    expect(calls.some((c) => c.includes("/encounters/enc-1/daily-record"))).toBe(true);
  });
});
