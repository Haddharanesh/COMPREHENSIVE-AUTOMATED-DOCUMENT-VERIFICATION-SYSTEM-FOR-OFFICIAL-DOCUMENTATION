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

function formatDetail(detail: unknown): string {
  if (!detail) return "Request failed";
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (typeof item === "string") return item;
        if (item && typeof item === "object" && "msg" in item) {
          return String((item as { msg: string }).msg);
        }
        return JSON.stringify(item);
      })
      .join("; ");
  }
  return JSON.stringify(detail);
}

async function parseError(res: Response): Promise<string> {
  const raw = await res.text();
  if (!raw) return `Request failed (${res.status})`;
  try {
    const data = JSON.parse(raw) as { detail?: unknown; message?: unknown };
    return formatDetail(data.detail ?? data.message ?? raw);
  } catch {
    if (/internal server error/i.test(raw)) {
      return "The analysis service restarted or is temporarily unavailable. Retry in a few seconds.";
    }
    return raw.slice(0, 400);
  }
}

function sleep(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms));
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
    throw new Error(await parseError(res));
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

  analyze: (documentId: number, correctedFields?: Record<string, string>, sync = false) =>
    request<DocumentDetail>(`/api/documents/analyze?sync=${sync}`, {
      method: "POST",
      body: JSON.stringify({ document_id: documentId, corrected_fields: correctedFields || null }),
    }),

  waitForAnalysis: async (
    documentId: number,
    onStatus?: (status: string) => void,
    timeoutMs = 180000
  ) => {
    const started = Date.now();
    while (Date.now() - started < timeoutMs) {
      try {
        const doc = await request<DocumentDetail>(`/api/documents/${documentId}`);
        onStatus?.(doc.processing_status);
        if (doc.processing_status === "completed") return doc;
        if (doc.processing_status === "failed") {
          throw new Error(doc.error_message || "Analysis failed");
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : "";
        const transient =
          /temporarily unavailable|Failed to fetch|network|ECONNRESET|Internal Server Error/i.test(
            message
          );
        if (!transient) throw err;
      }
      await sleep(2000);
    }
    throw new Error("Analysis is taking longer than expected. Check History for the latest status.");
  },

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
