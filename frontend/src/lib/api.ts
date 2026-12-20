import { useAppStore } from "./store";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export function buildFilterQuery(extra?: Record<string, string | number | undefined | null>): string {
  const { filters, activeDatasetId } = useAppStore.getState();
  const params = new URLSearchParams();
  if (activeDatasetId) params.set("dataset_id", activeDatasetId);
  if (filters.start_date) params.set("start_date", filters.start_date);
  if (filters.end_date) params.set("end_date", filters.end_date);
  if (filters.region && filters.region !== "All") params.set("region", filters.region);
  if (filters.category && filters.category !== "All") params.set("category", filters.category);
  if (filters.channel && filters.channel !== "All") params.set("channel", filters.channel);
  if (extra) {
    Object.entries(extra).forEach(([k, v]) => {
      if (v !== undefined && v !== null && String(v) !== "") {
        params.set(k, String(v));
      }
    });
  }
  const qs = params.toString();
  return qs ? `?${qs}` : "";
}

export async function apiFetch<T = unknown>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = useAppStore.getState().token;
  const headers = new Headers(options.headers || {});
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: "include",
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const json = await res.json();
      detail = typeof json?.detail === "string" ? json.detail : JSON.stringify(json?.detail || detail);
    } catch {
      // keep default
    }
    if (res.status === 401 && typeof window !== "undefined" && !path.includes("/auth/")) {
      useAppStore.getState().logoutLocal();
    }
    throw new ApiError(detail, res.status);
  }
  return res.json() as Promise<T>;
}

export async function apiDownload(path: string, fallbackName: string): Promise<void> {
  const token = useAppStore.getState().token;
  const headers = new Headers();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const res = await fetch(`${API_BASE}${path}`, { headers, credentials: "include" });
  if (!res.ok) {
    throw new ApiError(`Download failed (${res.status})`, res.status);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = fallbackName;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
