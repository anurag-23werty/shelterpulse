# Data: sources, pipeline and limits

`python -m pipeline run` refreshes everything; `--offline` rebuilds from files already downloaded.
Then `make train` (model) and `make sim` (policy comparison).

## How it works
1. **Fetch** (`pipeline/fetch.py`): one request per second per site, retries, content checks. Every response is kept
   unchanged in `data/raw/` (git-ignored) with its SHA-256 and time in `manifest.jsonl`.
2. **Parse and validate** (`pipeline/sources/`, `src/shelterpulse/quality.py`): rows that break a rule go to
   `data/quarantine.csv` with the reason. They are never silently fixed or dropped.
3. **Merge**: re-runs are safe. If a source changes a past figure, the old value is logged in `history_revisions.csv`.
4. **Check, then publish**: if any check fails, no file in `data/` changes. Results are in `data/quality_report.json`.
   One check blocks phone numbers and email addresses (DUSIB pages list staff contacts).

## Sources
| Output | Source | Coverage |
|---|---|---|
| `shelters.csv`, `history.csv` | DUSIB occupancy report and shelter pages (delhishelterboard.in) | 383 shelters, 30 nights |
| `rescue_daily.csv` | DUSIB Daily Rescue Reports | 750 nights, winters 2016-17 to 2021-22 |
| `teams.csv` | DUSIB Winter Action Plan 2025-26 | 14 of 15 team areas (cluster 2 has no shelter this winter) |
| `weather_daily.csv`, rescue-night temperatures | Open-Meteo | same nights as above |
| missing coordinates | OpenStreetMap Nominatim, by landmark | 140 shelters, approximate (`geocode: landmark`) |

## The simulator: what is real and what is not
DUSIB publishes nightly totals, not individual calls, so calls are reconstructed inside each real night.
- **Real:** rescue count, hourly temperature, team areas and hours, shelters, occupancy, refusal and not-found rates,
  tent sites used as places where people sleep out.
- **From published surveys:** gender (IGSSS 2009, quoted in Mander 2010), age and family size (Mangal et al. 2018).
- **Assumed:** time of each call, 500 m scatter around sites, 10% unwell, cover 60/30/10, 15% seen before, 10 min handling,
  and the road speeds in `travel.py`.
- **Mixed periods:** rescue nights are from 2016-22, shelters and occupancy from Nov-Dec 2026, and team areas from the
  2025-26 plan. A Nov 2026 news report gives the same setup for this winter: 15 teams, 10 PM to 4 AM.

## Known limits
- Rescue counts are completed pickups, not requests, so true demand is higher.
- January 2019 has very high nights (up to 641 people). They sit in a sustained surge, so they are kept.
- The Mangal survey covers one family shelter, so its age mix may not match people sleeping out.
- The forecast has been tested on 7 nights only (11-17 Dec 2026), and is weakest when a shelter's report is late.
