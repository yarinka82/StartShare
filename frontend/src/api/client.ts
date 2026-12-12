import i18n from "../i18n";
import type {
  Deck,
  Dictionaries,
  FeedFilters, FeedPageDto, FeedRespondInput, InvestorProfile, InvestorProfileInput,
  InvestorState,
  LegalDocItem,
  Mandate, MandateHistoryDto,
  MandateInput,
  Profile, ReportPayload, StartupIntroDto,
  User
} from "./types";

export class ApiError extends Error {
  status: number;
  data: unknown;
  constructor(status: number, data: unknown) {
    const message =
      data && typeof data === "object" && "detail" in data
        ? String((data as { detail: string }).detail)
        : `API error ${status}`;
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

function getCookie(name: string): string | null {
  const m = document.cookie.match(new RegExp("(?:^|; )" + name + "=([^;]*)"));
  return m ? decodeURIComponent(m[1]) : null;
}

function safeJson(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

const lang = () => i18n.resolvedLanguage ?? "de";



type Method = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

let csrfPending: Promise<string> | null = null;
async function ensureCsrf(): Promise<string> {
  const existing = getCookie("csrftoken");
  if (existing) return existing;
  csrfPending ??= fetch("/api/auth/csrf/", { credentials: "same-origin" })
    .then(() => getCookie("csrftoken") ?? "")
    .finally(() => { csrfPending = null; });
  return csrfPending;
}

async function baseHeaders(method: Method): Promise<Record<string, string>> {
  const h: Record<string, string> = { Accept: "application/json", "Accept-Language": lang() };
  if (method !== "GET") h["X-CSRFToken"] = await ensureCsrf();
  return h;
}

async function request<T>(path: string, method: Method = "GET", body?: unknown): Promise<T> {
  const headers = await baseHeaders(method);
  if (body !== undefined) headers["Content-Type"] = "application/json";

  let res: Response;
  try {
    res = await fetch(path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      credentials: "same-origin",
      keepalive: method === "PATCH", // последний автосейв переживёт сворачивание страницы
    });
  } catch {
    throw new ApiError(0, null);
  }
  const text = await res.text();
  const data = text ? safeJson(text) : null;
  if (!res.ok) throw new ApiError(res.status, data);
  return data as T;
}

const UPLOAD_TIMEOUT_MS = 5 * 60_000;

/** Upload with progress (fetch cannot report upload progress). */
async function uploadDeck(file: File, onProgress: (percent: number) => void, signal?: AbortSignal): Promise<Deck> {
  const headers = await baseHeaders("POST"); // Content-Type не ставим: boundary добавит браузер
  return new Promise<Deck>((resolve, reject) => {
    if (signal?.aborted) return reject(new ApiError(0, null));

    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/profile/deck/");
    for (const [k, v] of Object.entries(headers)) xhr.setRequestHeader(k, v);
    xhr.timeout = UPLOAD_TIMEOUT_MS;

    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress(Math.round((e.loaded / e.total) * 100));
    };
    xhr.onload = () => {
      const data = xhr.responseText ? safeJson(xhr.responseText) : null;
      if (xhr.status >= 200 && xhr.status < 300) resolve(data as Deck);
      else reject(new ApiError(xhr.status, data));
    };
    xhr.onerror = xhr.onabort = xhr.ontimeout = () => reject(new ApiError(0, null));
    signal?.addEventListener("abort", () => xhr.abort(), { once: true });

    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  });
}

export const api = {
  // ── auth ──────────────────────────────────────────────
  me: () => request<User>("/api/auth/me/"),
  register: (data: { email: string; password: string; role: string; accept_agb: boolean; accept_datenschutz: boolean }) =>
    request<{ detail: string }>("/api/auth/register/", "POST", data),
  verifyEmail: (token: string) => request("/api/auth/verify-email/", "POST", { token }),
  resendVerification: (email: string) => request("/api/auth/resend-verification/", "POST", { email }),
  login: (email: string, password: string) => request<User>("/api/auth/login/", "POST", { email, password }),
  logout: () => request<void>("/api/auth/logout/", "POST"),
  forgotPassword: (email: string) => request("/api/auth/password-reset/", "POST", { email }),
  resetPassword: (uid: string, token: string, new_password: string) =>
    request("/api/auth/password-reset/confirm/", "POST", { uid, token, new_password }),
  deleteAccount: (password: string) =>
    request<{ detail: string }>("/api/auth/delete-account/", "POST", { password }),
  getActiveLegalDocs: (language = lang()) =>
    request<Record<string, LegalDocItem>>(`/api/auth/legal-documents/?lang=${encodeURIComponent(language)}`),

  // ── startup: profile & deck ───────────────────────────
  dictionaries: () => request<Dictionaries>("/api/dictionaries/"),
  getProfile: () => request<Profile>("/api/profile/"),
  patchProfile: (data: Record<string, unknown>) => request<Profile>("/api/profile/", "PATCH", data),
  uploadDeck,
  deleteDeck: () => request<void>("/api/profile/deck/", "DELETE"),
  deckDownloadUrl: "/api/profile/deck/download/",

  // ── startup: intros ───────────────────────────────────
  getStartupIntros: () => request<StartupIntroDto[]>("/api/startups/intros/"),
  respondToStartupIntro: (id: string, action: "freigabe" | "nein") =>
    request<{ status: string; decision: string }>(`/api/startups/intros/${id}/respond/`, "POST", { action }),

  // ── investor: state, profile, mandate ─────────────────
  investorState: () => request<InvestorState>("/api/investor/"),
  confirmInvestorStatus: () => request<InvestorState>("/api/investor/confirm-status/", "POST", { accept: true }),
  saveInvestorProfile: (body: InvestorProfileInput) =>
    request<InvestorProfile>("/api/investor/profile/", "PUT", body),
  saveMandate: (data: MandateInput) => request<Mandate>("/api/investor/mandate/", "PUT", data),
  getMandateHistory: () => request<MandateHistoryDto[]>("/api/investor/mandate/history/"),

  // ── investor: feed ────────────────────────────────────
  getFeedSummary: () =>
    request<{ total: number; new: number; digest_enabled: boolean }>("/api/investor/feed/summary/"),
  getFeed: (f: FeedFilters, cursor?: string | null) => {
    const p = new URLSearchParams();
    f.sector.forEach((v) => p.append("sector", v));
    f.stage.forEach((v) => p.append("stage", v));
    f.country.forEach((v) => p.append("country", v));
    if (f.onlyNew) p.set("only_new", "1");
    if (f.onlyDigest) p.set("only_digest", "1");
    if (cursor) p.set("cursor", cursor);
    p.set("limit", "10");
    return request<FeedPageDto>(`/api/investor/feed/?${p.toString()}`);
  },
  respondToFeedCard: (id: string, body: FeedRespondInput) =>
    request<{ id: string; action: string }>(`/api/investor/feed/${id}/respond/`, "POST", body),
  markDigestOpened: (id: string) => request<void>(`/api/investor/digests/${id}/opened/`, "POST", {}),

  // ── DSA reports ───────────────────────────────────────
  submitReport: (startupPublicId: string, data: ReportPayload) =>
    request<{ status: string; report_id: string }>(`/api/startups/${startupPublicId}/report/`, "POST", data),

  // ── staff ─────────────────────────────────────────────
  toggleUserActive: (userId: number) =>
    request<{ id: number; is_active: boolean }>(`/api/auth/staff/users/${userId}/toggle-active/`, "POST"),
  decideReport: (reportId: number, body: { decision: string; decision_note: string }) =>
    request<{ detail?: string }>(`/api/auth/staff/reports/${reportId}/decide/`, "POST", body),
};
