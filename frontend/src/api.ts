import { staffToken } from "./auth/staff";
import seed from "../../data/refuar-shelters.json";
import { shelters as sampleShelters } from "./rescue/fixtures";
import type { Alert, NightSearch, NightShelter, Shelter, Who } from "./types";

const BASE = import.meta.env.VITE_API_URL;
export const mockMode = import.meta.env.VITE_USE_MOCK === "true";
const key = "refuar-demo-shelters";
const stored = (): Shelter[] => {
  const raw = localStorage.getItem(key);
  const source = raw ? JSON.parse(raw) : seed;
  return source.map((s: Shelter) => ({ ...s, availableCapacity: Math.max(0, s.totalCapacity - s.occupied), ageHours: Math.max(0, (Date.now() - Date.parse(s.lastUpdated)) / 3600000), stale: Date.now() - Date.parse(s.lastUpdated) > 21600000 }));
};
const save = (items: Shelter[]) => localStorage.setItem(key, JSON.stringify(items));

async function call<T>(path: string, method = "GET", body?: unknown, privateRoute = false): Promise<T> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (privateRoute) {
    headers.Authorization = `Bearer ${await staffToken()}`;
  }
  const r = await fetch(`${BASE}${path}`, { method, headers, body: body ? JSON.stringify(body) : undefined });
  if (!r.ok) throw new Error(`${r.status}: ${(await r.json()).error ?? "Request failed"}`);
  return r.json();
}
const km = (a: number, b: number, c: number, d: number) => {
  const rad = Math.PI / 180, x = (c - a) * rad, y = (d - b) * rad;
  return 12742 * Math.asin(Math.sqrt(Math.sin(x / 2) ** 2 + Math.cos(a * rad) * Math.cos(c * rad) * Math.sin(y / 2) ** 2));
};
const demoAlerts = (): Alert[] => stored().flatMap(s => ([ ["waterLitres", s.occupied * 2], ["foodServings", s.occupied], ["blankets", s.occupied] ] as [keyof Shelter["resources"], number][]).filter(([k, threshold]) => s.resources[k] < threshold).map(([k, threshold]) => ({ shelterId: s.shelterId, shelterName: s.name, resource: k, current: s.resources[k], threshold, deficit: threshold - s.resources[k], severity: (s.resources[k] < threshold / 2 ? "CRITICAL" : "WARNING") as Alert["severity"] })));

/** Three sample shelters for working on the page without a backend (VITE_USE_MOCK=true). */
const sampleSearch = (people: number, lat: number, lon: number): NightSearch => {
  const shelters: NightShelter[] = sampleShelters.map(s => ({ code: s.shelter_code, name: s.name, type: null, purpose: s.purpose, lat: s.lat, lon: s.lon, approximate: false, capacity: s.capacity, bedsLikely: s.forecast?.p10 ?? null, bedsExpected: s.forecast?.p50 ?? null, reportedAt: null, old: false }));
  return { night: null, updatedAt: null, withoutLocation: 0, shelters, matches: shelters.filter(s => (s.bedsExpected ?? 0) >= people).map(s => ({ code: s.code, distanceKm: Math.round(km(lat, lon, s.lat, s.lon) * 10) / 10, likely: (s.bedsLikely ?? 0) >= people })).sort((a, b) => a.distanceKm - b.distanceKm) };
};

export const findNightShelters = async (q: { people: number; who: Who; lat: number; lon: number }): Promise<NightSearch> => mockMode
  ? sampleSearch(q.people, q.lat, q.lon)
  : call(`/night-shelters?people=${q.people}&who=${q.who}&lat=${q.lat}&lon=${q.lon}`);

export const api = {
  operatorShelters: async (): Promise<Shelter[]> => mockMode ? stored() : call("/me/shelters", "GET", undefined, true),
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
