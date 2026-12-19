// Mirrors docs/CONTRACTS.md
// DUSIB reports a night once, at about 9 AM the next day, so 12-15 h old is normal in the evening. See docs/CONTRACTS.md
export const STALE_HOURS = 24;
export type Forecast = { p10: number; p50: number; p90: number; updated_at: string };
export type Shelter = {
  shelter_code: string; name: string; purpose: string; capacity: number;
  lat: number; lon: number; stale_hours: number; forecast?: Forecast; last_night_occ?: number;
};
export type Report = {
  report_id: string; lat: number; lon: number; age_group: string; gender: string; group_size: number;
  cover_type: string; injured_or_unwell: boolean; created_at: string; score: number; critical: boolean;
  breakdown: Record<string, number>; explanation?: string; status: string;
};
export type PlanItem = { team: string | null; report: string; shelter: string | null; eta_min: number | null; reasons: string[] };
export type Team = {
  team_id: string; status: string; seats: number | null;
  job: { report_id: string; status: "assigned" | "accepted" | "on_site"; since: string; shelter: string; people: number } | null;
};

