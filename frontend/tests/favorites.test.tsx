import type { ReactNode } from "react";
import { QueryClient } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import type { PatientSummary } from "@/core/api/types";
import { MemoryTokenStore } from "@/core/auth/tokenStore";
import { ApiProvider } from "@/hooks/api";
import { keys, usePatientSearch, useToggleFavorite } from "@/hooks/queries";

const patient: PatientSummary = {
  id: "pat-01",
  name: "Jana Nováková",
  birth_date: "1970-01-01",
  rc: "995101/0001",
  case_ids: ["SYN-0001"],
  is_favorite: false,
  room: "standardní oddělení",
  ward: "standardní oddělení",
  room_number: null,
};

const json = (body: unknown) =>
  new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });

describe("favorite toggle", () => {
  it("does not re-run the open patient search", async () => {
    let searchCalls = 0;
    const fetchImpl = async (input: string, init?: RequestInit) => {
      const url = String(input);
      if (url.includes("/patients?q=")) {
        searchCalls += 1;
        return json([patient]);
      }
      if (url.includes("/me/favorites/")) return new Response(null, { status: init?.method === "PUT" ? 204 : 200 });
      return json([]);
    };
    const tokenStore = new MemoryTokenStore();
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const wrapper = ({ children }: { children: ReactNode }) => (
      <ApiProvider tokenStore={tokenStore} queryClient={qc} fetchImpl={fetchImpl}>
        {children}
      </ApiProvider>
    );
    const { result } = renderHook(() => ({ search: usePatientSearch("Novák"), toggle: useToggleFavorite() }), { wrapper });

    await waitFor(() => expect(result.current.search.data).toHaveLength(1));
    expect(searchCalls).toBe(1);

    await act(async () => {
      await result.current.toggle.mutateAsync({ patient, add: true });
      // give a potential (unwanted) search refetch time to start
      await new Promise((r) => setTimeout(r, 50));
    });

    expect(searchCalls).toBe(1);
    expect(result.current.search.isFetching).toBe(false);
    expect(qc.getQueryData<PatientSummary[]>(keys.favorites)?.map((p) => p.id)).toEqual(["pat-01"]);
  });
});
