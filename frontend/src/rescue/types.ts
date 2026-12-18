// Mirrors docs/CONTRACTS.md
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
export type Team = { team_id: string; lat: number; lon: number; status: string };

