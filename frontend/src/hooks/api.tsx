import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { QueryClient, QueryClientProvider, useQueryClient } from "@tanstack/react-query";
import { ApiClient } from "@/core/api/client";
import type { Me } from "@/core/api/types";
import type { TokenStore } from "@/core/auth/tokenStore";

interface AuthState {
  user: Me | null;
  ready: boolean;
  login: (login: string, password: string) => Promise<Me>;
  logout: () => Promise<void>;
}

const ApiContext = createContext<ApiClient | null>(null);
const AuthContext = createContext<AuthState | null>(null);

export function useApi(): ApiClient {
  const c = useContext(ApiContext);
  if (!c) throw new Error("ApiProvider missing");
  return c;
}

export function useAuth(): AuthState {
  const a = useContext(AuthContext);
  if (!a) throw new Error("ApiProvider missing");
  return a;
}

function AuthProvider({ client, children }: { client: ApiClient; children: ReactNode }) {
  const qc = useQueryClient();
  const [user, setUser] = useState<Me | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let alive = true;
    (async () => {
      if (await client.getToken()) {
        try {
          const me = await client.me();
          if (alive) setUser(me);
        } catch {
          await client.setToken(null);
        }
      }
      if (alive) setReady(true);
    })();
    return () => {
      alive = false;
    };
  }, [client]);

  const login = useCallback(
    async (l: string, p: string) => {
      const me = await client.login(l, p);
      qc.clear();
      setUser(me);
      return me;
    },
    [client, qc],
  );
  const logout = useCallback(async () => {
    await client.logout();
    qc.clear();
    setUser(null);
  }, [client, qc]);

  const value = useMemo(() => ({ user, ready, login, logout }), [user, ready, login, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function ApiProvider({
  tokenStore,
  baseUrl = "",
  queryClient,
  fetchImpl,
  children,
}: {
  tokenStore: TokenStore;
  baseUrl?: string;
  queryClient?: QueryClient;
  fetchImpl?: (input: string, init?: RequestInit) => Promise<Response>;
  children: ReactNode;
}) {
  const [qc] = useState(() => queryClient ?? new QueryClient({ defaultOptions: { queries: { retry: 1, staleTime: 15_000 } } }));
  const [client] = useState(() => new ApiClient({ baseUrl, tokenStore, fetch: fetchImpl }));
  return (
    <ApiContext.Provider value={client}>
      <QueryClientProvider client={qc}>
        <AuthProvider client={client}>{children}</AuthProvider>
      </QueryClientProvider>
    </ApiContext.Provider>
  );
}
