import { fetchAuthSession } from "aws-amplify/auth";
import seed from "../../data/refuar-shelters.json";
import type { Alert, Needs, Recommendation, Shelter } from "./types";

const BASE = import.meta.env.VITE_API_URL;
export const mockMode = import.meta.env.VITE_USE_MOCK === "true";
export let usingCachedData = false;
const key = "refuar-demo-shelters";
export const cachedAt = () => localStorage.getItem("refuar-cache-at");
const stored = (): Shelter[] => {
  const raw = localStorage.getItem(key);
  const source = raw ? JSON.parse(raw) : seed;
  return source.map((s: Shelter) => ({ ...s, availableCapacity: Math.max(0, s.totalCapacity - s.occupied), ageHours: Math.max(0, (Date.now() - Date.parse(s.lastUpdated)) / 3600000), stale: Date.now() - Date.parse(s.lastUpdated) > 21600000 }));
};
const save = (items: Shelter[]) => localStorage.setItem(key, JSON.stringify(items));
const cachedShelters = (): Shelter[] => (JSON.parse(localStorage.getItem("refuar-cache") || "[]") as Shelter[]).map(s => ({ ...s, ageHours: Math.max(0, (Date.now() - Date.parse(s.lastUpdated)) / 3600000), stale: Date.now() - Date.parse(s.lastUpdated) > 21600000 }));

async function call<T>(path: string, method = "GET", body?: unknown, privateRoute = false): Promise<T> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (privateRoute) {
    const token = (await fetchAuthSession()).tokens?.idToken?.toString();
    if (!token) throw new Error("Sign in to continue");
    headers.Authorization = `Bearer ${token}`;
  }
  const r = await fetch(`${BASE}${path}`, { method, headers, body: body ? JSON.stringify(body) : undefined });
  if (!r.ok) throw new Error(`${r.status}: ${(await r.json()).error ?? "Request failed"}`);
  return r.json();
}
const km = (a: number, b: number, c: number, d: number) => {
  const rad = Math.PI / 180, x = (c - a) * rad, y = (d - b) * rad;
  return 12742 * Math.asin(Math.sqrt(Math.sin(x / 2) ** 2 + Math.cos(a * rad) * Math.cos(c * rad) * Math.sin(y / 2) ** 2));
};
const demoRecommend = (needs: Needs, shelters = stored()): Recommendation[] => shelters.filter(s => s.status === "OPEN" && s.availableCapacity >= needs.familySize && needs.requiredFacilities.every(k => s.facilities[k as keyof typeof s.facilities])).map(s => {
  const distanceKm = km(needs.latitude, needs.longitude, s.latitude, s.longitude);
  const scoreBreakdown = { distance: Math.max(0, 1 - distanceKm / 25), capacity: Math.min(1, s.availableCapacity / Math.max(20, needs.familySize * 5)), facilities: Object.values(s.facilities).filter(Boolean).length / 4, freshness: Math.max(0, 1 - s.ageHours / 24) };
  const score = Math.round(1000 * (scoreBreakdown.distance * .30 + scoreBreakdown.capacity * .30 + scoreBreakdown.facilities * .25 + scoreBreakdown.freshness * .15)) / 10;
  return { shelter: s, distanceKm: Math.round(distanceKm * 10) / 10, score, scoreBreakdown, reasons: [`${s.availableCapacity} spaces available`, `${distanceKm.toFixed(1)} km straight-line distance`] };
}).sort((a, b) => b.score - a.score);
const demoAlerts = (): Alert[] => stored().flatMap(s => ([ ["waterLitres", s.occupied * 2], ["foodServings", s.occupied], ["blankets", s.occupied] ] as [keyof Shelter["resources"], number][]).filter(([k, threshold]) => s.resources[k] < threshold).map(([k, threshold]) => ({ shelterId: s.shelterId, shelterName: s.name, resource: k, current: s.resources[k], threshold, deficit: threshold - s.resources[k], severity: (s.resources[k] < threshold / 2 ? "CRITICAL" : "WARNING") as Alert["severity"] })));

export const api = {
  shelters: async (): Promise<Shelter[]> => {
    if (mockMode) return stored();
    try {
      const items = await call<Shelter[]>("/shelters");
      usingCachedData = false;
      localStorage.setItem("refuar-cache", JSON.stringify(items));
      localStorage.setItem("refuar-cache-at", new Date().toISOString());
      return items;
    } catch (error) {
      const cached = localStorage.getItem("refuar-cache");
      if (!cached) throw error;
      usingCachedData = true;
      return cachedShelters();
    }
  },
  recommend: async (needs: Needs): Promise<Recommendation[]> => {
    if (mockMode) return demoRecommend(needs);
    try { return (await call<{recommendations: Recommendation[]}>("/recommend", "POST", needs)).recommendations; }
    catch (error) { const cached = cachedShelters(); if (!cached.length) throw error; usingCachedData = true; return demoRecommend(needs, cached); }
  },
  update: async (id: string, version: number, body: Partial<Shelter>): Promise<Shelter> => {
    if (!mockMode) return call(`/shelters/${id}`, "PATCH", { version, ...body }, true);
    const items = stored(); const i = items.findIndex(s => s.shelterId === id);
    if (i < 0 || items[i].version !== version) throw new Error("Shelter changed; refresh and retry");
    items[i] = { ...items[i], ...body, version: version + 1, lastUpdated: new Date().toISOString() }; save(items); return items[i];
  },
  resources: async (id: string, version: number, resources: Shelter["resources"]): Promise<Shelter> => {
    if (!mockMode) return call(`/shelters/${id}/resources`, "PATCH", { version, resources }, true);
    return api.update(id, version, { resources });
  },
  alerts: async (): Promise<Alert[]> => mockMode ? demoAlerts() : call("/alerts", "GET", undefined, true),
  analytics: async () => mockMode ? { shelters: stored().length, open: stored().filter(s => s.status === "OPEN").length, availableSpaces: stored().filter(s => s.status === "OPEN").reduce((n, s) => n + s.availableCapacity, 0), alerts: demoAlerts().length } : call<{shelters: number; open: number; availableSpaces: number; alerts: number}>("/analytics", "GET", undefined, true),
  summary: async () => mockMode ? { generatedBy: "rules", text: `${demoAlerts().length} resource shortages require review.`, alerts: demoAlerts() } : call<{generatedBy: string; text: string; alerts: Alert[]}>("/summary", "POST", {}, true),
};
