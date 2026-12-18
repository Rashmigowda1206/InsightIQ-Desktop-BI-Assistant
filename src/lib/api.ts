import { getBackendPortFromTauri, isTauriRuntime } from "./tauri";

const WEB_API_BASE = (
  ((import.meta as any).env?.VITE_API_BASE_URL as string | undefined) || ""
).replace(/\/$/, "");

let baseUrl = isTauriRuntime() ? "http://127.0.0.1:8765" : WEB_API_BASE;
let authToken: string | null = localStorage.getItem("insightiq_token");

export async function initApiBaseUrl(): Promise<string> {
  if (!isTauriRuntime()) {
    baseUrl = WEB_API_BASE;
    return baseUrl;
  }
  const port = await getBackendPortFromTauri();
  baseUrl = `http://127.0.0.1:${port}`;
  return baseUrl;
}

export function getApiBaseUrl(): string {
  return baseUrl;
}

export function setAuthToken(token: string | null): void {
  authToken = token;
  if (token) {
    localStorage.setItem("insightiq_token", token);
  } else {
    localStorage.removeItem("insightiq_token");
  }
}

export function getAuthToken(): string | null {
  return authToken;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers || {});
  if (authToken) {
    headers.set("Authorization", `Bearer ${authToken}`);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const resp = await fetch(`${baseUrl}${path}`, { ...options, headers });
  if (!resp.ok) {
    let msg = `Request failed (${resp.status})`;
    try {
      const err = await resp.json();
      if (err?.detail) msg = typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail);
    } catch {
      // ignore json parse failure
    }
    throw new Error(msg);
  }
  return resp.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; version: string; duckdb_version: string; data_dir: string; uptime_seconds: number }>("/api/health"),

  // Auth
  enterLocalMode: (full_name = "Local Analyst", workspace_name = "Local Desktop Workspace") =>
    request<{ access_token: string; user: any }>("/api/auth/local", {
      method: "POST",
      body: JSON.stringify({ full_name, workspace_name }),
    }),
  register: (payload: { email: string; password: string; full_name: string; workspace_name: string; mode: "local" | "cloud" }) =>
    request<{ access_token: string; user: any }>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  login: (email: string, password: string) =>
    request<{ access_token: string; user: any }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => request<{ user: any }>("/api/auth/me"),
  updateProfile: (payload: { full_name?: string; workspace_name?: string; mode?: "local" | "cloud" }) =>
    request<{ user: any }>("/api/auth/profile", { method: "PATCH", body: JSON.stringify(payload) }),
  changePassword: (current_password: string, new_password: string) =>
    request<{ ok: boolean; message: string }>("/api/auth/password", {
      method: "POST",
      body: JSON.stringify({ current_password, new_password }),
    }),

  // Datasets
  listDatasets: () => request<{ datasets: any[] }>("/api/datasets"),
  loadSampleDataset: () => request<{ dataset: any; reused: boolean }>("/api/datasets/load-sample", { method: "POST" }),
  uploadDataset: (file: File, name?: string) => {
    const fd = new FormData();
    fd.append("file", file);
    if (name) fd.append("name", name);
    return request<{ dataset: any }>("/api/datasets/upload", { method: "POST", body: fd });
  },
  importDatasetPath: (file_path: string, name?: string) =>
    request<{ dataset: any }>("/api/datasets/import-path", {
      method: "POST",
      body: JSON.stringify({ file_path, name }),
    }),
  getDataset: (id: string) => request<{ dataset: any }>(`/api/datasets/${id}`),
  previewDataset: (id: string, limit = 100, offset = 0) =>
    request<{ columns: string[]; rows: unknown[][] }>(`/api/datasets/${id}/preview?limit=${limit}&offset=${offset}`),
  renameDataset: (id: string, name: string) =>
    request<{ dataset: any }>(`/api/datasets/${id}`, { method: "PATCH", body: JSON.stringify({ name }) }),
  cleanDataset: (id: string, payload: { drop_duplicates: boolean; fill_numeric_missing: string; fill_categorical_missing: string }) =>
    request<{ dataset: any }>(`/api/datasets/${id}/clean`, { method: "POST", body: JSON.stringify(payload) }),
  deleteDataset: (id: string) => request<{ ok: boolean }>(`/api/datasets/${id}`, { method: "DELETE" }),

  // Analytics
  getOverview: (datasetId: string, filters: { date_from?: string; date_to?: string; category?: string; region?: string } = {}) => {
    const qs = new URLSearchParams();
    if (filters.date_from) qs.set("date_from", filters.date_from);
    if (filters.date_to) qs.set("date_to", filters.date_to);
    if (filters.category && filters.category !== "All") qs.set("category", filters.category);
    if (filters.region && filters.region !== "All") qs.set("region", filters.region);
    const q = qs.toString();
    return request<any>(`/api/analytics/${datasetId}/overview${q ? `?${q}` : ""}`);
  },
  getStudio: (datasetId: string, section: "sales" | "customers" | "products" | "profit", filters: { date_from?: string; date_to?: string; category?: string; region?: string } = {}) => {
    const qs = new URLSearchParams();
    if (filters.date_from) qs.set("date_from", filters.date_from);
    if (filters.date_to) qs.set("date_to", filters.date_to);
    if (filters.category && filters.category !== "All") qs.set("category", filters.category);
    if (filters.region && filters.region !== "All") qs.set("region", filters.region);
    const q = qs.toString();
    return request<any>(`/api/analytics/${datasetId}/studio/${section}${q ? `?${q}` : ""}`);
  },
  runSql: (dataset_id: string, sql: string) =>
    request<{ sql: string; columns: string[]; rows: any[]; row_count: number; execution_ms: number }>("/api/analytics/query", {
      method: "POST",
      body: JSON.stringify({ dataset_id, sql }),
    }),

  // Assistant
  listConversations: () => request<{ conversations: any[] }>("/api/assistant/conversations"),
  getConversation: (id: string) => request<{ conversation: any; messages: any[] }>(`/api/assistant/conversations/${id}`),
  deleteConversation: (id: string) => request<{ ok: boolean }>(`/api/assistant/conversations/${id}`, { method: "DELETE" }),
  askAssistant: (dataset_id: string, question: string, conversation_id?: string | null) =>
    request<any>("/api/assistant/ask", {
      method: "POST",
      body: JSON.stringify({ dataset_id, question, conversation_id }),
    }),
  listSavedQueries: () => request<{ saved_queries: any[] }>("/api/assistant/saved-queries"),
  saveQuery: (payload: { dataset_id?: string; title: string; question: string; sql_query?: string | null }) =>
    request<{ saved_query: any }>("/api/assistant/saved-queries", { method: "POST", body: JSON.stringify(payload) }),
  deleteSavedQuery: (id: string) => request<{ ok: boolean }>(`/api/assistant/saved-queries/${id}`, { method: "DELETE" }),

  // Forecasting & Insights
  runForecast: (payload: { dataset_id: string; target: string; horizon_days: 7 | 30 | 90; model_type: string }) =>
    request<any>("/api/forecasting/run", { method: "POST", body: JSON.stringify(payload) }),
  getInsights: (datasetId: string) => request<any>(`/api/insights/${datasetId}`),

  // Reports
  listReports: () => request<{ reports: any[] }>("/api/reports"),
  generateReport: (payload: { dataset_id: string; title?: string; report_format: "pdf" | "xlsx" | "csv"; sections?: string[] }) =>
    request<{ report: any }>("/api/reports/generate", { method: "POST", body: JSON.stringify(payload) }),
  previewReport: (id: string) => request<any>(`/api/reports/${id}/preview`),
  downloadReportBytes: async (id: string): Promise<Uint8Array> => {
    const headers = new Headers();
    if (authToken) headers.set("Authorization", `Bearer ${authToken}`);
    const resp = await fetch(`${baseUrl}/api/reports/${id}/download`, { headers });
    if (!resp.ok) throw new Error(`Download failed (${resp.status})`);
    const buf = await resp.arrayBuffer();
    return new Uint8Array(buf);
  },
  renameReport: (id: string, title: string) =>
    request<{ report: any }>(`/api/reports/${id}`, { method: "PATCH", body: JSON.stringify({ title }) }),
  deleteReport: (id: string) => request<{ ok: boolean }>(`/api/reports/${id}`, { method: "DELETE" }),

  // Connections
  listConnections: () => request<{ connections: any[] }>("/api/connections"),
  listConnectionLogs: () => request<{ logs: any[] }>("/api/connections/logs"),
  createConnection: (payload: any) => request<{ connection: any }>("/api/connections", { method: "POST", body: JSON.stringify(payload) }),
  updateConnection: (id: string, payload: any) =>
    request<{ connection: any }>(`/api/connections/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  testConnection: (id: string) => request<{ result: any; connection: any }>(`/api/connections/${id}/test`, { method: "POST" }),
  listRemoteTables: (id: string) => request<{ tables: string[] }>(`/api/connections/${id}/tables`),
  importRemoteTable: (id: string, table_name: string, dataset_name?: string) =>
    request<{ dataset: any }>(`/api/connections/${id}/import-table`, {
      method: "POST",
      body: JSON.stringify({ table_name, dataset_name }),
    }),
  deleteConnection: (id: string) => request<{ ok: boolean }>(`/api/connections/${id}`, { method: "DELETE" }),

  // Settings
  getSettings: () => request<{ settings: any }>("/api/settings"),
  updateSettings: (payload: any) => request<{ settings: any }>("/api/settings", { method: "PUT", body: JSON.stringify(payload) }),
  clearWorkspaceData: () => request<{ ok: boolean; message: string }>("/api/settings/clear-data", { method: "POST" }),
};

export function formatCurrency(value: number, currency = "USD"): string {
  try {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency,
      maximumFractionDigits: value >= 1000 ? 0 : 2,
    }).format(value);
  } catch {
    return `$${value.toLocaleString()}`;
  }
}

export function formatNumber(value: number): string {
  return new Intl.NumberFormat("en-US").format(Math.round(value));
}
