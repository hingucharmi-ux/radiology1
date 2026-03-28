import { apiBase } from "../config";

import type { User } from "./types";

const STORAGE_ACCESS = "radiology_access_token";
const STORAGE_REFRESH = "radiology_refresh_token";
const STORAGE_USER = "radiology_user";

export function getAccessToken(): string | null {
  return localStorage.getItem(STORAGE_ACCESS);
}

export function getRefreshToken(): string | null {
  return localStorage.getItem(STORAGE_REFRESH);
}

export function getStoredUser(): User | null {
  try {
    const raw = localStorage.getItem(STORAGE_USER);
    if (!raw) return null;
    return JSON.parse(raw) as User;
  } catch {
    return null;
  }
}

export function setAuth(access: string, refresh: string, user: User): void {
  localStorage.setItem(STORAGE_ACCESS, access);
  localStorage.setItem(STORAGE_REFRESH, refresh);
  localStorage.setItem(STORAGE_USER, JSON.stringify(user));
}

export function clearTokens(): void {
  localStorage.removeItem(STORAGE_ACCESS);
  localStorage.removeItem(STORAGE_REFRESH);
  localStorage.removeItem(STORAGE_USER);
}

async function refreshAccess(): Promise<boolean> {
  const refresh = getRefreshToken();
  if (!refresh) return false;
  const res = await fetch(`${apiBase()}/api/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refresh }),
  });
  if (!res.ok) return false;
  const data = (await res.json()) as { access_token: string; refresh_token: string };
  localStorage.setItem(STORAGE_ACCESS, data.access_token);
  localStorage.setItem(STORAGE_REFRESH, data.refresh_token);
  return true;
}

export type ApiError = { detail: string | { loc?: unknown[]; msg?: string }[] };

export async function apiFetch(
  path: string,
  init: RequestInit & { skipAuth?: boolean } = {}
): Promise<Response> {
  const { skipAuth, ...rest } = init;
  const headers = new Headers(rest.headers);
  if (!skipAuth) {
    const token = getAccessToken();
    if (token) headers.set("Authorization", `Bearer ${token}`);
  }
  if (rest.body && typeof rest.body === "string" && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let res = await fetch(`${apiBase()}${path}`, { ...rest, headers });

  if (res.status === 401 && !skipAuth) {
    const ok = await refreshAccess();
    if (ok) {
      const h2 = new Headers(rest.headers);
      const t = getAccessToken();
      if (t) h2.set("Authorization", `Bearer ${t}`);
      if (rest.body && typeof rest.body === "string" && !h2.has("Content-Type")) {
        h2.set("Content-Type", "application/json");
      }
      res = await fetch(`${apiBase()}${path}`, { ...rest, headers: h2 });
    }
  }

  return res;
}

export async function parseError(res: Response): Promise<string> {
  try {
    const j = (await res.json()) as ApiError;
    if (typeof j.detail === "string") return j.detail;
    if (Array.isArray(j.detail)) {
      return j.detail.map((d) => (typeof d === "object" && d && "msg" in d ? String(d.msg) : JSON.stringify(d))).join("; ");
    }
  } catch {
    /* ignore */
  }
  return res.statusText || "Request failed";
}
