/** Server-side access to the tutor API. The token never reaches the browser. */
const API = (process.env.LEARNOS_API || "http://127.0.0.1:8800").trim().replace(/\/+$/, "");
const AUTH: HeadersInit = process.env.APP_TOKEN
  ? { "x-app-token": process.env.APP_TOKEN.trim() }
  : {};

export async function apiGet<T>(path: string): Promise<T | null> {
  try {
    const r = await fetch(`${API}${path}`, { cache: "no-store", headers: AUTH });
    return r.ok ? ((await r.json()) as T) : null;
  } catch {
    return null;
  }
}

export function ago(ts: number) {
  const m = Math.max(1, Math.round(Date.now() / 1000 / 60 - ts / 60));
  if (m < 60) return `${m} min ago`;
  const h = Math.round(m / 60);
  return h < 24 ? `${h} h ago` : `${Math.round(h / 24)} d ago`;
}

export const KIND_ICON: Record<string, string> = {
  pdf: "▣", web: "◇", epub: "▦", text: "▤", youtube: "▶", code: "⌗",
};
