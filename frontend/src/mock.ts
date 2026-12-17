import type { Shelter, Report, Team, PlanItem } from "./types";
// Build the UI against this until M3's API is live (VITE_USE_MOCK=true)
export const shelters: Shelter[] = [
  { shelter_code: "013", name: "Jhandewalan Road", purpose: "general", capacity: 90, lat: 28.644, lon: 77.200, stale_hours: 0.7, forecast: { p10: 6, p50: 9, p90: 11, updated_at: "" } },
  { shelter_code: "054", name: "Delhi Gate", purpose: "general", capacity: 50, lat: 28.640, lon: 77.240, stale_hours: 7.2, forecast: { p10: 0, p50: 2, p90: 6, updated_at: "" } },
  { shelter_code: "021", name: "Women's shelter (sample)", purpose: "women", capacity: 40, lat: 28.655, lon: 77.225, stale_hours: 1.0, forecast: { p10: 8, p50: 12, p90: 15, updated_at: "" } },
];
export const reports: Report[] = [
  { report_id: "r_a", lat: 28.651, lon: 77.231, age_group: "elderly", gender: "male", group_size: 1, cover_type: "open", injured_or_unwell: false, created_at: new Date(Date.now() - 22 * 60000).toISOString(), score: 86, critical: false, breakdown: { vuln: 35, exposure: 27, waiting: 6, cover: 12, repeat: 0 }, explanation: "86 = Vulnerability 35 + Exposure 27 (5C) + Waiting 6 (22 min) + Cover 12 (open)", status: "open" },
  { report_id: "r_b", lat: 28.589, lon: 77.253, age_group: "adult", gender: "female", group_size: 1, cover_type: "partial", injured_or_unwell: false, created_at: new Date(Date.now() - 50 * 60000).toISOString(), score: 71, critical: false, breakdown: { vuln: 28, exposure: 24, waiting: 12, cover: 6, repeat: 0 }, status: "open" },
];
export const teams: Team[] = [
  { team_id: "team_1", lat: 28.66, lon: 77.23, status: "free" },
  { team_id: "team_3", lat: 28.63, lon: 77.21, status: "free" },
];
export const plan: PlanItem[] = [
  { team: "team_3", report: "r_a", shelter: "013", eta_min: 9, reasons: ["priority 86", "Shelter 013: 6-11 free beds, reported 40 min ago", "Shelter 054 skipped: P10 free beds 0 (stale 7 h)"] },
];
