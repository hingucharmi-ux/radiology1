/** API origin without trailing slash. Empty = same origin (Vite dev proxy). */
export function apiBase(): string {
  return (import.meta.env.VITE_API_URL ?? "").replace(/\/$/, "");
}

export function wsBase(): string {
  const explicit = import.meta.env.VITE_API_URL;
  if (explicit) {
    return explicit.replace(/^http/, "ws").replace(/\/$/, "");
  }
  return `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}`;
}

/** Dashboard URL for the external Radiology workspace (no trailing slash). */
export function dashboardUrl(): string {
  return (import.meta.env.VITE_DASHBOARD_URL ?? "").replace(/\/$/, "");
}
