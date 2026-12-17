import type {
  DashboardStatistics,
  DocumentDetail,
  DocumentHistoryItem,
  DocumentType,
  User,
} from "@/types";

// Empty = same-origin (recommended in production behind Next.js rewrites / Coolify domain)
const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("auth_token");
}

export function setToken(token: string) {
  localStorage.setItem("auth_token", token);
}

export function clearToken() {
  localStorage.removeItem("auth_token");
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers || {});
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (!(options.body instanceof FormData) && !headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let detail = "Request failed";
    try {
      const data = await res.json();
      detail = data.detail || JSON.stringify(data);
    } catch {
      detail = await res.text();
    }
    throw new Error(typeof detail === "string" ? detail : "Request failed");
  }
  if (res.status === 204) return undefined as T;
  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("application/json")) return res.json();
  return res as unknown as T;
}

export const api = {
  register: (body: { name: string; email: string; password: string }) =>
    request<User>("/api/auth/register", { method: "POST", body: JSON.stringify(body) }),

  login: async (body: { email: string; password: string }) => {
    const data = await request<{ access_token: string }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(body),
    });
    setToken(data.access_token);
    return data;
  },

  me: () => request<User>("/api/auth/me"),

  health: () => request<{ status: string; cnn_model_available: boolean; risk_model_available: boolean }>("/api/health"),

  dashboard: () => request<DashboardStatistics>("/api/dashboard/statistics"),

  history: () => request<{ total: number; items: DocumentHistoryItem[] }>("/api/documents/history"),

  upload: async (documentType: DocumentType, file: File, backFile?: File | null) => {
    const form = new FormData();
    form.append("document_type", documentType);
    form.append("file", file);
    if (backFile) form.append("back_file", backFile);
    return request<{
      id: number;
      document_type: string;
      original_filename: string;
      processing_status: string;
      upload_date: string;
      has_back_image: boolean;
      message: string;
    }>("/api/documents/upload", { method: "POST", body: form });
  },

  analyze: (documentId: number, correctedFields?: Record<string, string>, sync = true) =>
    request<DocumentDetail>(`/api/documents/analyze?sync=${sync}`, {
      method: "POST",
      body: JSON.stringify({ document_id: documentId, corrected_fields: correctedFields || null }),
    }),

  getDocument: (id: number) => request<DocumentDetail>(`/api/documents/${id}`),

  reportJson: (id: number) => request<Record<string, unknown>>(`/api/documents/${id}/report`),

  reportPdfUrl: (id: number) => `${API_BASE}/api/documents/${id}/report/pdf`,

  imageUrl: (id: number, kind: "original" | "processed" | "ela" | "back" | "highlight") =>
    `${API_BASE}/api/documents/${id}/image/${kind}`,

  deleteDocument: (id: number) =>
    request<{ status: string; id: number }>(`/api/documents/${id}`, { method: "DELETE" }),

  fetchProtectedBlob: async (url: string) => {
    const token = getToken();
    const res = await fetch(url, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) throw new Error("Failed to fetch file");
    return res.blob();
  },
};
