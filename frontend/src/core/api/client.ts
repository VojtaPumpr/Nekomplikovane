import type {
  AnalysisJob,
  Complication,
  ComplicationsResponse,
  ConsentItem,
  DayDetail,
  DocumentView,
  EncounterSummary,
  Grade,
  DailyRecord,
  ImportRecord,
  IndicatorTable,
  Me,
  MedicationResponse,
  OperationView,
  PatientDetail,
  PatientSummary,
  ReasonCode,
  VisitNote,
  StatsQuery,
  TimelineResponse,
  TokenResponse,
} from "./types";
import type { TokenStore } from "../auth/tokenStore";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

type FetchLike = (input: string, init?: RequestInit) => Promise<Response>;

export interface ApiClientOptions {
  baseUrl: string; // "" on the web (same origin), absolute URL in the mobile app
  tokenStore: TokenStore;
  fetch?: FetchLike;
  onUnauthorized?: () => void;
}

/** Thin typed client for /api/v1. No DOM APIs – works in browsers and React Native. */
export class ApiClient {
  private token: string | null = null;
  private loaded = false;
  private readonly fetchImpl: FetchLike;

  constructor(private readonly opts: ApiClientOptions) {
    this.fetchImpl = opts.fetch ?? ((input, init) => fetch(input, init));
  }

  async getToken(): Promise<string | null> {
    if (!this.loaded) {
      this.token = await this.opts.tokenStore.load();
      this.loaded = true;
    }
    return this.token;
  }

  async setToken(token: string | null): Promise<void> {
    this.token = token;
    this.loaded = true;
    await this.opts.tokenStore.save(token);
  }

  private async request<T>(method: string, path: string, body?: unknown, form?: FormData): Promise<T> {
    const headers: Record<string, string> = { Accept: "application/json" };
    const token = await this.getToken();
    if (token) headers.Authorization = `Bearer ${token}`;
    if (body !== undefined) headers["Content-Type"] = "application/json";
    const res = await this.fetchImpl(`${this.opts.baseUrl}/api/v1${path}`, {
      method,
      headers,
      body: form ?? (body !== undefined ? JSON.stringify(body) : undefined),
    });
    if (res.status === 401) this.opts.onUnauthorized?.();
    if (!res.ok) {
      let message = `Chyba ${res.status}`;
      try {
        const data = await res.json();
        if (typeof data?.detail === "string") message = data.detail;
        else if (Array.isArray(data?.detail)) message = "Neplatný požadavek.";
      } catch {
        /* not JSON */
      }
      throw new ApiError(res.status, message);
    }
    if (res.status === 204) return undefined as T;
    return (await res.json()) as T;
  }

  // auth
  async login(login: string, password: string): Promise<Me> {
    const data = await this.request<TokenResponse>("POST", "/auth/login", { login, password });
    await this.setToken(data.access_token);
    return data.user;
  }
  logout = () => this.setToken(null);
  me = () => this.request<Me>("GET", "/me");

  // patients
  searchPatients = (q: string) => this.request<PatientSummary[]>("GET", `/patients?q=${encodeURIComponent(q)}`);
  favorites = () => this.request<PatientSummary[]>("GET", "/me/favorites");
  addFavorite = (id: string) => this.request<void>("PUT", `/me/favorites/${encodeURIComponent(id)}`);
  removeFavorite = (id: string) => this.request<void>("DELETE", `/me/favorites/${encodeURIComponent(id)}`);
  patient = (id: string) => this.request<PatientDetail>("GET", `/patients/${encodeURIComponent(id)}`);
  consents = (id: string) => this.request<ConsentItem[]>("GET", `/patients/${encodeURIComponent(id)}/consents`);
  encounters = (id: string) => this.request<EncounterSummary[]>("GET", `/patients/${encodeURIComponent(id)}/encounters`);

  // encounter views
  complications = (eid: string) => this.request<ComplicationsResponse>("GET", `/encounters/${eid}/complications`);
  timeline = (eid: string) => this.request<TimelineResponse>("GET", `/encounters/${eid}/timeline`);
  day = (eid: string, day: number) => this.request<DayDetail>("GET", `/encounters/${eid}/days/${day}`);
  operation = (eid: string) => this.request<OperationView>("GET", `/encounters/${eid}/operation`);
  medication = (eid: string) => this.request<MedicationResponse>("GET", `/encounters/${eid}/medication`);
  document = (eid: string, docId: string) => this.request<DocumentView>("GET", `/encounters/${eid}/documents/${docId}`);

  // review
  confirm = (cid: string, grade?: Grade) => this.request<Complication>("POST", `/complications/${cid}/confirm`, grade ? { grade } : {});
  reject = (cid: string, reason_code: ReasonCode, reason_text?: string) =>
    this.request<Complication>("POST", `/complications/${cid}/reject`, { reason_code, reason_text });
  regrade = (cid: string, grade: Grade, reason_code: ReasonCode, reason_text?: string) =>
    this.request<Complication>("POST", `/complications/${cid}/regrade`, { grade, reason_code, reason_text });
  undo = (cid: string) => this.request<Complication>("POST", `/complications/${cid}/undo`);
  removeCitation = (cid: string, citationId: string, reason_text?: string) =>
    this.request<Complication>("POST", `/complications/${cid}/citations/${citationId}/remove`, reason_text ? { reason_text } : {});
  restoreCitation = (cid: string, citationId: string) =>
    this.request<Complication>("POST", `/complications/${cid}/citations/${citationId}/restore`);

  // analyses and imports
  startAnalysis = (eid: string) => this.request<AnalysisJob>("POST", `/encounters/${eid}/analyses`, {});
  job = (id: string) => this.request<AnalysisJob>("GET", `/analyses/${id}`);
  importFiles = (form: FormData) => this.request<{ imports: ImportRecord[] }>("POST", "/imports", undefined, form);

  // today's record (denní záznam): draft = visit note, saved = FHIR DocumentReference
  dailyRecord = (eid: string, date?: string) =>
    this.request<DailyRecord>("GET", `/encounters/${eid}/daily-record${date ? `?date=${encodeURIComponent(date)}` : ""}`);
  saveDailyRecord = (eid: string, text: string, date?: string) =>
    this.request<DailyRecord>("POST", `/encounters/${eid}/daily-record`, { text, ...(date ? { date } : {}) });
  saveVisitNote = (eid: string, date: string, text: string) =>
    this.request<VisitNote>("PUT", `/encounters/${eid}/visit-note`, { date, text });

  // management statistics (role management / admin)
  pancreasStats = (q: StatsQuery = {}) => {
    const params = Object.entries(q)
      .filter(([, v]) => v !== undefined && v !== null)
      .map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`)
      .join("&");
    return this.request<IndicatorTable>("GET", `/stats/pancreas-resections${params ? `?${params}` : ""}`);
  };
}
