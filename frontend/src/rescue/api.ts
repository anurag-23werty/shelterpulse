import { staffToken } from "../auth/staff";
import type { PlanItem, Report, Shelter, Team } from "./types";

export const synthetic = import.meta.env.VITE_USE_MOCK === "true";
export const backendConfigured = Boolean(import.meta.env.VITE_RESCUE_API_URL);

export async function request<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  if (!backendConfigured) throw new Error("Configure the rescue API to load operational data.");
  const token = await staffToken();
  const response = await fetch(import.meta.env.VITE_RESCUE_API_URL.replace(/\/$/, "") + path, {
    method: body === undefined ? "GET" : "POST",
    headers: { Authorization: `Bearer ${token}`, ...(body === undefined ? {} : { "Content-Type": "application/json" }) },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  });
  if (!response.ok) {
    const reason = response.status < 500 ? (await response.json().catch(() => null))?.error : undefined;
    throw new Error(reason ? `${reason}.` : `Rescue API returned ${response.status}.`);
  }
  return response.json();
}

export interface Snapshot {
  reports: Report[];
  shelters: Shelter[];
  teams: Team[] | null; // null: could not be loaded, the queue still works without it
}

export async function loadSnapshot(signal: AbortSignal): Promise<Snapshot> {
  if (synthetic) {
    const { reports, shelters, teams } = await import("./fixtures");
    return { reports, shelters, teams };
  }
  const [reports, shelters, teams] = await Promise.all([
    request<Report[]>("/queue", undefined, signal),
    request<Shelter[]>("/shelters", undefined, signal),
    request<Team[]>("/teams", undefined, signal).catch(() => null),
  ]);
  return { reports, shelters, teams };
}

export async function generatePlan(): Promise<PlanItem[]> {
  if (synthetic) return (await import("./fixtures")).plan;
  return (await request<{ plan: PlanItem[] }>("/dispatch/plan", {})).plan;
}
