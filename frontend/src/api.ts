import type { Application, ApplicationInput, Stats, Status, User } from "./types";

const BASE: string = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const TOKEN_KEY = "jt_token";

export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* storage can be blocked; the user just has to log in again next time */
  }
}

let onUnauthorized: (() => void) | null = null;
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  onUnauthorized = handler;
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

function formatDetail(detail: unknown): string | undefined {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((d: { loc?: unknown[]; msg?: string }) => {
        const field = Array.isArray(d.loc) ? d.loc.slice(1).join(".") : "";
        return field ? `${field}: ${d.msg ?? "invalid"}` : (d.msg ?? "invalid");
      })
      .join("; ");
  }
  return undefined;
}

interface RequestOptions {
  method?: string;
  body?: unknown;
  auth?: boolean;
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  const token = getToken();
  if (token && options.auth !== false) headers.Authorization = `Bearer ${token}`;

  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, {
      method: options.method ?? "GET",
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new ApiError("Cannot reach the server. Is the backend running?", 0);
  }

  if (res.status === 204) return undefined as T;
  const data = (await res.json().catch(() => null)) as { detail?: unknown } | null;
  if (!res.ok) {
    if (res.status === 401 && options.auth !== false) onUnauthorized?.();
    throw new ApiError(formatDetail(data?.detail) ?? res.statusText, res.status);
  }
  return data as T;
}

interface TokenResponse {
  access_token: string;
  user: User;
}

export const api = {
  register: (name: string, email: string, password: string) =>
    request<TokenResponse>("/auth/register", { method: "POST", body: { name, email, password }, auth: false }),
  login: (email: string, password: string) =>
    request<TokenResponse>("/auth/login", { method: "POST", body: { email, password }, auth: false }),
  me: () => request<User>("/auth/me"),

  list: () => request<Application[]>("/applications"),
  create: (input: ApplicationInput) => request<Application>("/applications", { method: "POST", body: input }),
  update: (id: number, input: Partial<ApplicationInput>) =>
    request<Application>(`/applications/${id}`, { method: "PATCH", body: input }),
  remove: (id: number) => request<void>(`/applications/${id}`, { method: "DELETE" }),
  move: (id: number, status: Status, position: number) =>
    request<Application>(`/applications/${id}/move`, { method: "POST", body: { status, position } }),

  reminders: () => request<Application[]>("/reminders"),
  stats: () => request<Stats>("/stats"),
  tips: (applicationId: number, resumeText: string) =>
    request<{ tips: string }>("/ai/resume-tips", {
      method: "POST",
      body: { application_id: applicationId, resume_text: resumeText },
    }),
};
