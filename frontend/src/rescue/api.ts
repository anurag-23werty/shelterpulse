import { fetchAuthSession } from "aws-amplify/auth";
import type { PlanItem, Report, Shelter } from "./types";

export const synthetic = import.meta.env.VITE_USE_MOCK === "true";
export const backendConfigured = Boolean(import.meta.env.VITE_RESCUE_API_URL);

export async function request<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  if (!backendConfigured) throw new Error("Configure the rescue API to load operational data.");
  const token = (await fetchAuthSession()).tokens?.idToken?.toString();
  if (!token) throw new Error("Sign in to access the rescue workspace.");
  const response = await fetch(import.meta.env.VITE_RESCUE_API_URL.replace(/\/$/, "") + path, {
    method: body === undefined ? "GET" : "POST",
    headers: { Authorization: `Bearer ${token}`, ...(body === undefined ? {} : { "Content-Type": "application/json" }) },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  });
  if (!response.ok) throw new Error(`Rescue API returned ${response.status}.`);
  return response.json();
}

export interface Snapshot {
  reports: Report[];
  shelters: Shelter[];
  readiness: { availableTeams: number } | null;
}

export async function loadSnapshot(signal: AbortSignal): Promise<Snapshot> {
  if (synthetic) {
    const { reports, shelters, teams } = await import("./fixtures");
    return { reports, shelters, readiness: { availableTeams: teams.filter(team => team.status === "free").length } };
  }
  const [reports, shelters] = await Promise.all([
    request<Report[]>("/queue", undefined, signal),
    request<Shelter[]>("/shelters", undefined, signal),
  ]);
  return { reports, shelters, readiness: null };
}

export async function generatePlan(): Promise<PlanItem[]> {
  if (synthetic) return (await import("./fixtures")).plan;
  return (await request<{ plan: PlanItem[] }>("/dispatch/plan", {})).plan;
}
