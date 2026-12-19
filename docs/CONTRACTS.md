# Contracts between modules

These JSON shapes are the agreement between M1, M2, M3 and M4. Build against them with fake data.
Times are ISO-8601 UTC strings. Coordinates are decimal degrees.

## Shelter (DynamoDB `Shelters`, API `GET /shelters`)
```json
{
  "shelter_code": "050",
  "nsid": "50",
  "name": "Kasturba Nagar Shahdara Near Cremation Ground",
  "section": "RCC BUILDING",
  "purpose": "general",            // general | women | family | children | other
  "capacity": 110,
  "lat": 28.67, "lon": 77.29,
  "last_night_occ": 22,
  "last_report_date": "2026-12-16",     // last night with a figure
  "last_reported_at": "2026-12-17T03:22:47+00:00",  // when DUSIB received it (UTC)
  "geocode": "dusib",              // dusib | landmark (approximate) | manual; lat/lon absent = unknown location
  "stale_hours": 3.5,
  "forecast": {"p10": 4, "p50": 12, "p90": 20, "updated_at": "2026-12-17T14:00:00Z",
               "night": "2026-12-17", "basis": "model"},
  "pending_placements": 0
}
```
`forecast.pX` are **free beds** (not occupancy). p10 is pessimistic.
`forecast.basis`: `model`, or `no_recent_report` (nothing reported for 7 nights: beds are 0, show as "unknown", not "full").
`stale_hours`: figures for a night arrive about 9 AM the next day, so 12-15 h is **normal** in the evening.
Treat > 24 h as stale (a report was missed), not > 6 h. 999 = never reported.
`purpose: other` = drug treatment, disability and recovery units: not for general intake.

## History row (`data/history.csv`, produced by M1, consumed by M2)
`shelter_code,date,day_occ,night_occ,capacity,reported_at,src` (occupancy as head counts; unreported nights have no row)

## Weather (`data/weather_daily.csv` and DynamoDB `Weather`)
`date,point,min_app_temp,min_temp,max_wind,min_visibility,precip` where `date` D = the night 18:00 D to 08:00 D+1 IST
Live item: `{"point": "central", "hours": [{"ts": "...", "app_temp": 6.1, "wind": 9.0, "visibility": 800, "precip": 0}]}`

## Report (DynamoDB `Reports`, `POST /reports`)
```json
{
  "report_id": "r_9f2c",
  "lat": 28.642, "lon": 77.219,
  "age_group": "elderly",           // child | adult | elderly
  "gender": "male",                 // male | female | other | unknown
  "group_size": 1,
  "is_family": false,
  "with_child": false,
  "injured_or_unwell": false,
  "cover_type": "open",             // open | partial | enclosed
  "repeat_sighting": false,
  "status": "open",                 // open | assigned | placed | not_found
  "created_at": "2026-12-17T16:40:00Z",
  "score": 86.0,
  "critical": false,
  "breakdown": {"vuln": 35.0, "exposure": 27.0, "waiting": 13.0, "cover": 11.0, "repeat": 0.0}
}
```
No names, photos or phone numbers: `POST /reports` keeps only the fields above and answers 400 if one is wrong.
`age_group` is the OLDEST person. `gender` is `male` if the group includes a man, `unknown` if not known. `group_size` is 1-4 (one team's seats). TTL 7 days.

## Team (DynamoDB `Teams`)
`{"team_id": "team_3", "lat": 28.63, "lon": 77.22, "status": "free", "seats": 4}`

`GET /teams` (coordinators only) lists every team. `job` is null unless the team is on one:
`{"team_id": "team_3", "status": "busy", "seats": 4, "job": {"report_id": "r_9f2c", "status": "accepted", "since": "2026-12-19T15:10:00+00:00", "shelter": "Jhandewalan Road", "people": 2}}`

## Plan item (`POST /dispatch/plan` response)
```json
{"team": "team_3", "report": "r_9f2c", "shelter": "013", "eta_min": 9,
 "reasons": ["highest priority 86", "Shelter 013: 6-11 free beds, reported 40 min ago",
             "Shelter 021 skipped: women-only (Cedar)"]}
```

## Assignment status (`POST /assignments/{id}/status`)
`{"status": "accepted" | "on_site" | "placed" | "not_found"}`

## Simulation results (`sim/results.json`, `GET /sim/compare`)
The file also has `sensitivity` (same shape for other team counts), `variants` and 95% intervals; the chart needs only `policies`.
`own_area` is how DUSIB works today. What is real and what is assumed: `docs/DATA.md`.
```json
{"nights": 321, "teams": 14,
 "policies": {
   "own_area":     {"hp_wait_min": 0, "hp_over_30_pct": 0, "wrong_shelter_trips": 0, "placed": 0},
   "fcfs":         {"hp_wait_min": 0, "hp_over_30_pct": 0, "wrong_shelter_trips": 0, "placed": 0},
   "nearest":      {"hp_wait_min": 0, "hp_over_30_pct": 0, "wrong_shelter_trips": 0, "placed": 0},
   "shelterpulse": {"hp_wait_min": 0, "hp_over_30_pct": 0, "wrong_shelter_trips": 0, "placed": 0}}}
```
