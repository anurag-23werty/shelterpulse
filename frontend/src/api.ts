import { fetchAuthSession } from "aws-amplify/auth";
import * as mock from "./mock";

const BASE = import.meta.env.VITE_API_URL;
const USE_MOCK = import.meta.env.VITE_USE_MOCK === "true";

async function call<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const token = (await fetchAuthSession()).tokens?.idToken?.toString() ?? "";
  const r = await fetch(`${BASE}${path}`, {
    method, headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`);
  return r.json();
}

export const api = {
  shelters: () => (USE_MOCK ? Promise.resolve(mock.shelters) : call("/shelters")),
  queue: () => (USE_MOCK ? Promise.resolve(mock.reports) : call("/queue")),
  plan: () => (USE_MOCK ? Promise.resolve({ plan: mock.plan, cedar_denies: [] }) : call("/dispatch/plan", "POST")),
  confirm: (plan: unknown) => call("/dispatch/confirm", "POST", { plan }),
  myAssignments: () => call("/my/assignments"),
  setStatus: (id: string, status: string) => call(`/assignments/${id}/status`, "POST", { status }),
  sim: () => call("/sim/compare"),
};
