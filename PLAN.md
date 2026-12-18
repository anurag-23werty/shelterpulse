# ShelterPulse: end-to-end build plan

Source: *ShelterPulse Build Guide* (PDF) + a review of the current scaffold (17 Dec 2026).
Companion docs: [`TASKS.md`](TASKS.md) (tick-boxes), [`docs/CONTRACTS.md`](docs/CONTRACTS.md) (JSON shapes).

**Deadlines:** feature freeze **Sat 19 Dec, 23:00 IST**. Submit **Sun 20 Dec, 21:00 IST** (never at midnight).
**Rule:** every feature must feed one of three outputs: the **priority queue**, the **team assignment**
or the **shelter match**. If it doesn't, cut it.
**Order of work:** data → forecast → score → optimiser → simulation → AWS wiring → UI → video → write-up → submit.

Owners: **M1** data · **M2** ML + sim · **M3** backend/cloud · **M4** frontend + story.

---

## Where we are (scaffold review)

| Area | State |
|---|---|
| `scoring.py`, `travel.py`, `optimiser.py`, Cedar policies + tests | Done, matches the guide |
| DUSIB parser, backfill, geocode, weather scripts | Written, **not yet checked against the live site** |
| `template.yaml` (7 tables, 4 Lambdas, Cognito, HTTP API) | Mostly done. **No OpenSearch domain** |
| API routes (`src/handlers/api.py`) | All 9 exist. Several bugs (see below) |
| ML (`ml/`) | Written. **Features don't match `forecast_batch`** |
| Simulator (`sim/compare.py`) | **Stub returning zeros.** This is the proof; never cut it |
| Frontend | Map + queue only. **No login, field view, sim chart, audit, confirm, teams** |

### Known bugs to fix (referenced by ID in the phases below)

| ID | Bug | Fix | Phase | Owner |
|---|---|---|---|---|
| B1 | Shelters table never gets `lat`/`lon`/`purpose`, so geo search returns nothing and every report escalates | `scripts/load_shelters.py` upserts `shelters_geocoded.csv` into DynamoDB | 1 | M1 |
| B2 | `forecast_batch.features_for()` sends 4 features, the model trains on ~12 | Shared `src/shelterpulse/features.py` used by both | 2 | M2 |
| B3 | Only 7 days of history; 30-day % series parsed but never used | Convert `history_30d_pct × capacity` into `history.csv` rows | 1 | M1 |
| B4 | Weather archive API lags ~5 days, so recent nights have no weather | Fill the gap with forecast API `past_days=` | 1 | M1 |
| B5 | "Placed" doesn't change free beds on the map; counters use 1 not `group_size` | Effective free beds = `p10 − pending − placed_tonight`; use `group_size` | 3 | M3 |
| B6 | Browser `OPTIONS` preflight hits the JWT-protected `ANY /{proxy+}` route → 401 | Add `OPTIONS /{proxy+}` route with `Auth: NONE` | 3 | M3 |
| B7 | OpenSearch: no domain, no SigV4 signing, `geo_point` mapping never created | Domain in template, signed requests, create index before bulk | 3 | M3 |
| B8 | Replay mode reads `data/` which isn't packaged in Lambda | Read replay snapshot from S3 `replay/demo_snapshot.html` | 1 | M1 |
| B9 | No demo Cognito users / groups / `custom:team` | `scripts/create_demo_users.py` | 3 | M3 |
| B10 | No `GET /teams`, so the map can't show teams | Add route | 3 | M3 |
| B11 | Cedar denies logged only as a count | One AuditLog item per deny, with reason | 3 | M3 |
| B12 | `POST /reports` has no validation (missing `group_size` crashes authz) | Validate + defaults, 400 on bad input | 3 | M3 |
| B13 | `ApiFn` timeout 60 s, but HTTP API caps integrations at 30 s | `Timeout: 29` | 3 | M3 |
| B14 | `amplify.yml` lives in `frontend/`; Amplify monorepo builds read it from the repo root | Move to repo root (keep `appRoot: frontend`), verify on first build | 4 | M4 |

---

## Phase 0: Setup (Thu, first hour) · everyone

**Goal:** nobody loses Saturday to tooling.

- [ ] **All:** AWS Builder Center student verification done (entry impossible without it).
- [ ] **All:** Python **3.12** venv (Lambda runtime is 3.12; local conda is 3.10):
      `python3.12 -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt`
- [ ] **All:** `make test` green locally (scoring, optimiser, Cedar, parser).
- [ ] **M3:** AWS account, IAM user/SSO (no root), region **ap-south-1**, budgets **$20 and $50** with email alerts.
- [ ] **M3:** `sam build --use-container` works (cedarpy ships compiled code, so container build from day 1).
- [ ] **M3:** CI green on GitHub (`.github/workflows/ci.yml`).
- [ ] **M4:** `cd frontend && npm install && cp .env.example .env && npm run dev` shows the mock console.

**Exit gate:** `make test` green on every laptop and in CI; `sam build --use-container` succeeds.

---

## Phase 1: Data foundation (Thu evening → night) · M1 lead, M3 support

**Goal:** real DUSIB shelters with coordinates, purpose, 30-day history and weather, in CSVs, S3 and DynamoDB.
Live snapshots collecting overnight on AWS.

### M1
> **Built differently:** steps 1 to 6 are now one command, `python -m pipeline run`. See `docs/DATA.md`.

1. **Find the source.** Open the DUSIB occupancy page, F12 → Network → Fetch/XHR. JSON endpoint? Use it.
   Otherwise keep the HTML parser. Check the site's terms; 1 req/s, honest User-Agent.
2. **Fix `parse_report()`** in `src/shelterpulse/dusib.py` against the real page. Cut a real fixture into
   `tests/fixtures/` and extend `tests/test_dusib_parser.py`.
3. **Run the backfill:** `python scripts/backfill_dusib.py` → `data/demo_snapshot.html`, `data/shelters.csv`,
   `data/history.csv`.
4. **B3: 30-day history.** In `parse_detail()`, extract the chart's date labels as well as values. Write
   `night_occ = round(pct / 100 × capacity)` rows into `history.csv` for dates the main report doesn't cover.
   Mark the source column (`src = report | detail_pct`).
5. **Coordinates.** If the detail page's Google Maps link has lat/lon, use it; else `python scripts/geocode.py`
   → `data/shelters_geocoded.csv`. Hand-fix the 40 largest shelters on a map. Add a `geocode` column
   (`dusib | nominatim | manual | MISSING`) so the UI can mark unverified ones.
6. **B4: weather history.** `scripts/fetch_weather_history.py`: set `START`/`END` to the history range; use
   the archive API up to ~6 days ago and the forecast API with `past_days` for the rest. Output
   `data/weather_daily.csv` (`date,point,min_app_temp,min_temp,max_wind,precip`).
7. **B1: `scripts/load_shelters.py`.** Upsert static fields (`name, purpose, lat, lon, capacity, nsid, section,
   geocode`) from `shelters_geocoded.csv` into the Shelters table. Must not overwrite fields written by
   `ingest_dusib` / `forecast_batch`. Works against LocalStack (`AWS_ENDPOINT_URL`) and AWS.
8. **B8: replay.** Upload `demo_snapshot.html` to `s3://<raw-bucket>/replay/demo_snapshot.html`;
   `ingest_dusib` reads it from S3 when `DUSIB_REPLAY=true`.
9. Upload `history.csv`, `shelters_geocoded.csv`, `weather_daily.csv` to `s3://<raw-bucket>/datasets/`.

### M3
- `localstack start -d && make local-deploy`; `samlocal local invoke IngestDusibFn` writes snapshots locally.
- **Deploy to AWS tonight** (`sam deploy --guided` once). Invoke `IngestDusibFn` and `IngestWeatherFn` once
  by hand; then the 30-min schedule collects while we sleep.
- If DUSIB blocks AWS IPs: flip `DUSIB_REPLAY=true` and keep collecting from laptops into S3.

**Exit gate (Thu night):** `shelters_geocoded.csv` has every shelter with lat/lon + purpose; `history.csv`
has ≥ 21 days per shelter where available; `aws s3 ls .../raw/dusib/` shows new files every 30 min;
`aws dynamodb scan --table-name <Shelters> --max-items 3` shows lat/lon + `history_7d`.

---

## Phase 2: The brains, local Python first (Fri) · M2 lead, M3 support

**Goal:** a forecast with honest metrics, and a simulation with real headline numbers.

### 2a. Shared features (B2), M2, Fri 9–10 AM
- New `src/shelterpulse/features.py` with **one** `FEATURES` list and two functions:
  - `build_training_frame(history_df, shelters_df, weather_df)` → used by `ml/build_dataset.py`
  - `features_for_tonight(shelter, history, min_app_temp, now)` → used by `forecast_batch`
- Features: `capacity, lag_1, lag_7, roll_mean_7, roll_std_7, min_app_temp, temp_delta, dow, occ_rate_lag_1,
  purpose_{general,women,family,children,other}` (fixed one-hot list so columns never drift).
- Weather per shelter uses the **nearest point** (`weather.nearest_point`), not the city mean.
- Unit test: a shelter row built both ways produces identical feature vectors.

### 2b. Forecast model, M2, Fri 10 AM–1 PM
- `python ml/build_dataset.py && python ml/train.py` (quantiles P10/P50/P90, LightGBM).
- If per-shelter history is thin: one global model with shelter features (already the design).
- New `ml/evaluate.py`: MAE of P50 vs baseline `tonight = last night`; P10–P90 coverage (aim ≈ 80%);
  write `ml/metrics.json` + `docs/img/forecast_eval.png`. **Report whatever we get.**

### 2c. Score + optimiser review, M3, Fri 2–5 PM
- Already implemented. Add tests: Cedar deny shows in reasons; `group_size > free` skips shelter;
  more reports than teams; zero free teams → escalations only.
- Weights stay in `scoring.W`; document them in the write-up as NGO-tunable.

### 2d. Simulator, M2, Fri 2–9 PM (**never cut**)
> **Built differently:** it replays 321 real cold nights instead of the invented arrivals below. See `docs/DATA.md`.

Implement `sim/simulate_night.py` + `sim/compare.py`:
- **Clock:** 1-minute steps, 20:00 → 06:00 (600 steps). Feels-like temp from `cold_wave_profile()`.
- **Arrivals:** Poisson, base 1.5 reports / 10 min, ×2 when feels-like < 6 °C; attributes from `make_reports`
  logic (age, gender, family/child, injured, cover, repeat); hotspots around stations, ISBTs, AIIMS.
  Fixed seeds → reproducible.
- **Teams:** 4 teams at fixed bases; speed from `travel.travel_min`; pickup + drop-off ≈ 10 min.
- **Shelters:** real shelters with coordinates and purpose. **True** free beds tonight = capacity − an
  actual night from held-out history (so naive policies can hit a full shelter). Forecast p10/p50/p90 from
  the model (or the heuristic before 2b is ready).
- **Policies:**
  - `fcfs`: oldest open report → nearest free team → nearest shelter with last-reported free beds > 0, purpose ignored.
  - `nearest`: newest report → nearest free team → same naive shelter choice.
  - `shelterpulse`: re-plan whenever a report arrives or a team frees, using `optimiser.plan` with
    forecast p10, `pending_placements` and Cedar eligibility.
- **Wrong-shelter trip:** arrive at a full or ineligible shelter → counts +1, re-route to the next shelter (adds time).
- **Metrics per policy (mean of 50 nights):** `hp_wait_min` (score ≥ 70), `hp_over_30_pct`,
  `wrong_shelter_trips`, `placed`. Shape as in CONTRACTS.md.
- **Outputs:** `sim/results.json`, `docs/img/sim_compare.png`; copy results to
  `src/handlers/sim_results.json` so `GET /sim/compare` serves it.
- `make sim` runs it end to end.

### 2e. SageMaker, M2, Fri 9 PM–midnight
- `python ml/sagemaker_job.py --role <SageMakerRole> --bucket <bucket>`: training job on `ml.m5.large`,
  **serverless** endpoint `shelterpulse-forecast`.
- Smoke-test: `aws sagemaker-runtime invoke-endpoint` with one feature row → `{p10,p50,p90}`.
- **Fallback (important):** `forecast_batch` with `USE_SAGEMAKER=false` loads `model.joblib` locally
  (Lambda layer with lightgbm + numpy) or, if the layer is too big, the current heuristic. One env-var flip.

**Exit gate (Fri night):** `ml/metrics.json` exists with MAE vs baseline + coverage; `sim/results.json` has
non-zero numbers for all three policies; SageMaker endpoint answers; `pytest` green.

---

## Phase 3: AWS integration (Fri night → Sat 12:00) · M3 lead

**Goal:** every API route works on the deployed stack with real data and real auth.

1. **`forecast_batch` on AWS:** uses `features.py`; writes `forecast` + `stale_hours` onto Shelters every
   30 min; widens range by `1 + stale_hours/12`; re-indexes OpenSearch.
2. **B7: OpenSearch.**
   - Add `AWS::OpenSearchService::Domain` to `template.yaml` behind a `DeployOpenSearch` condition
     (`t3.small.search`, 1 node, 10 GB gp3, access policy for the Lambda roles). **Not Serverless.**
     Create it **Saturday only**; develop against Docker OpenSearch locally.
   - SigV4-sign requests (`botocore.auth.SigV4Auth` or `requests-aws4auth`).
   - `ensure_index()` PUTs the `geo_point` mapping if the index is missing, before any bulk write.
   - Without an endpoint, keep the in-memory distance fallback (already there).
3. **B5: free beds that move.**
   - `confirm_dispatch`: `pending_placements += group_size`.
   - `placed`: `pending_placements −= group_size`, `placed_tonight += group_size`;
     `not_found`: `pending_placements −= group_size`.
   - `GET /shelters` returns `free_now = {p10,p50,p90} − pending − placed_tonight` (floored at 0); the optimiser
     uses the same. Reset `placed_tonight` when the night date (IST, noon to noon) changes.
   - Update CONTRACTS.md (Shelter gets `placed_tonight`, `free_now`).
4. **B6: CORS.** Add `OPTIONS /{proxy+}` route with `Auth: {Authorizer: NONE}`; verify a browser preflight.
5. **B9: Cognito demo users.** `scripts/create_demo_users.py`: 1 coordinator, 4 field teams
   (`custom:team = team_1..4`), 1 NGO viewer; `admin-create-user` with `MessageAction=SUPPRESS`,
   `email_verified=true`, permanent password, group membership. Credentials go in the README for judges.
6. **API fixes:** B10 `GET /teams`; B11 one AuditLog item per Cedar deny (report, shelter, reason);
   B12 validate `POST /reports`; B13 `Timeout: 29` on `ApiFn`.
7. **Demo seeding:** `scripts/seed_demo.py` gains `--drip N` (add one report every N seconds, for the
   "reports arrive" shot) and `--reset` (clear reports/assignments, free all teams).
   If tonight isn't cold, a `--cold-wave` flag writes a synthetic cold profile into the Weather table.
   **Say so in the video** ("simulated cold-wave night").
8. **Deploy + smoke test:** `sam build --use-container && sam deploy`; hand M4 the stack outputs
   (`ApiUrl`, `UserPoolId`, `UserPoolClientId`).

**Exit gate (Sat 12:00):** with a coordinator token, `curl` returns: `/shelters` (with lat/lon, forecast,
`free_now`), `/queue` (scored + explained), `/dispatch/plan` (plan items with reasons + Cedar denies),
`/dispatch/confirm`; with a field-team token, `/my/assignments` returns only that team's cases and
another team's assignment gives **403 (Cedar)**.

---

## Phase 4: Frontend + closed loop (Sat 12:00–20:00) · M4 lead

**Goal:** the full story works on the deployed URL, on a laptop and on a phone.

Build against mocks until Phase 3's exit gate, then flip `VITE_USE_MOCK=false`. Every API call in
`api.ts` gets a mock so the UI never breaks during development.

1. **Login + roles.** Amplify `signIn` (custom form, or add `@aws-amplify/ui-react` Authenticator).
   Read `cognito:groups` from the ID token: `coordinator` → console, `field_team` → field view,
   `ngo_viewer` → simulation + aggregates only.
2. **Coordinator console (desktop):**
   - **Map:** shelters coloured by `free_now.p10` (green ≥ 5, amber 1–4, red 0), faded when
     `stale_hours > 6`, ringed when coordinates unverified; report pins sized by score; team icons (`/teams`).
   - **Queue:** score, breakdown bars with legend, report age, **critical badge** pinned on top with
     "call emergency services", explanation line ("86 = Vulnerability 35 + …").
   - **Plan dispatch → Confirm:** each item shows team, shelter, ETA, reasons; Cedar-denied shelters
     shown in red ("women-only shelter, blocked by Cedar"); escalations highlighted.
   - **Weather strip:** tonight's feels-like curve.
   - **Tabs:** Simulation (Recharts bar chart of the three policies + forecast metrics), Audit log.
3. **Field-team view (phone):** current case card (Google Maps link to location, group size, needs,
   assigned shelter); big buttons **Accept / On site / Placed / Not found**. "Placed" changes the shelter
   colour on the coordinator map within one 10 s poll.
4. **Design pass:** dark night-ops theme, one accent colour, large numbers, no empty states.
   Every number answers a coordinator's question in under 3 seconds.
5. **Amplify Hosting (B14):** connect GitHub repo, `amplify.yml` at the repo root with `appRoot: frontend`,
   env vars set in the Amplify console. Every push to `main` redeploys.

**Exit gate (Sat 20:00):** on the Amplify URL: coordinator logs in → queue → plan → confirm;
field team (on a phone) logs in → Accept → Placed → coordinator map updates; Simulation and Audit tabs load.

---

## Phase 5: Hardening + feature freeze (Sat 20:00–23:00) · everyone

- Run the **acceptance test** below 3 times from a clean `seed_demo.py --reset`. Fix only what breaks it.
- Test from a private window and from a phone on mobile data.
- Check `sam logs -n ApiFn --stack-name shelterpulse --tail` for errors during a run.
- Fallback switches tested once each: `DUSIB_REPLAY=true`, `USE_SAGEMAKER=false`, OpenSearch off
  (in-memory geo fallback).
- **23:00: feature freeze.** After this, only bug fixes.

### End-to-end acceptance test
1. `python scripts/seed_demo.py --reset --reports 15` (+ `--cold-wave` if needed).
2. Coordinator logs in; map shows real shelters (colours + stale fading), teams and report pins.
3. `seed_demo.py --drip 20` adds reports; queue reorders within 10 s; a critical case pins to the top.
4. Open one card: breakdown adds up to the score; explanation is readable.
5. Plan dispatch: ≥ 1 assignment with reasons; ≥ 1 Cedar deny visible (e.g. adult man vs women's shelter);
   any no-bed case shows "escalate to control room".
6. Confirm; the shelter's free beds drop by `group_size` (pending).
7. Field team on phone: sees only its case; Accept → On site → Placed.
8. Coordinator map: shelter colour/count updated; team free again; report gone from queue.
9. A different field team tries that assignment → 403, and the deny is in the Audit tab.
10. Simulation tab shows the three policies with the same numbers as `sim/results.json`.

---

## Phase 6: Ship (Sun 20 Dec) · M4 lead, everyone contributes

| Time | Task | Owner | Done when |
|---|---|---|---|
| 09:00–12:00 | Bug fixes only; seed the demo night; architecture diagram with AWS icons (`docs/architecture.png`) | all / M4 | Acceptance test passes 3× |
| 12:00–16:00 | Record + edit video per `docs/VIDEO_SCRIPT.md` (1080p, zoom, captions, name AWS services aloud) | M4 | Under 3:00 |
| 16:00–19:00 | `docs/WRITEUP.md` + README with screenshots, numbers, setup steps, demo logins | M4 + all | Repo looks finished |
| 19:00–21:00 | Submit via form; open every link in a private window; save confirmation | M4 | **Submitted by 21:00** |

### Write-up sections (owner per section)
1. Problem, with sources quoted exactly (M4). NHRC Oct 2025 / NCRB 3,639 cold-wave exposure deaths
   2019–2023. NHRC Jan 2025 suo motu on an NGO report: **not an official cold-death count**; cite the
   parliamentary answer. Fact-check against the originals.
2. Why not another shelter finder: DUSIB's Rain Basera app + control room exist; we add decision support (M4).
3. User: night coordinator + field teams (M4).
4. How it works: forecast, score, optimiser, Cedar, field loop (M2 + M3).
5. AWS architecture: diagram + one line per service (M3).
6. Results: forecast vs baseline, coverage, simulation comparison (M2).
7. Ethics + limitations: synthetic reports, no personal data, 7-day TTL, straight-line travel, depends on
   DUSIB reporting quality, a human makes the final call (M1 + M4).
8. What's next: pilot with a control room/NGO, OSRM routing, other cities (M4).

### Video (target 2:50)
Story (0:00–0:35) → product (0:35–2:05: queue, breakdown, forecast range, stale warning, plan, Cedar deny,
phone loop) → proof (2:05–2:30: simulation + forecast numbers) → architecture (2:30–2:50).
Say clearly: **"shelter data is real, rescue reports are synthetic."** Numbers must match the write-up.

---

## Phase 7: Teardown (after judging)

1. Delete the OpenSearch domain and the SageMaker endpoint first (the only things that cost by the hour).
2. `sam delete --stack-name shelterpulse`.
3. Empty and delete S3 buckets (raw + SAM artifacts + SageMaker bucket).
4. Keep the repo and the video.

---

## AWS services and their jobs

| Service | Job | Phase |
|---|---|---|
| Lambda | Ingest DUSIB, ingest weather, forecast batch, API | 1–3 |
| API Gateway (HTTP) | HTTPS API with Cognito JWT authorizer | 3 |
| S3 | Raw snapshots, replay file, datasets, model artifacts | 1–2 |
| DynamoDB | Shelters, Snapshots, Weather, Reports (TTL 7 d), Teams, Assignments, AuditLog | 1–3 |
| SageMaker AI | Train + serve P10/P50/P90 occupancy (serverless endpoint) | 2 |
| OpenSearch | Geo search: eligible shelters within 8 km | 3 |
| Cedar | Shelter eligibility + who can see/change what | 2–3 |
| Cognito | Coordinator / field team / NGO viewer roles | 3 |
| Amplify | Host the React app | 4 |
| SAM CLI | All infrastructure as code | 0–3 |
| LocalStack | Local Lambda/DynamoDB/S3 testing | 1–3 |

Only non-AWS data service: Open-Meteo (weather, free, no key).

---

## Syncs and integration checkpoints

Syncs at **10:00, 18:00, 23:00 IST** (15 min): done, blocked, contract changes.
Any change to `docs/CONTRACTS.md` gets a heads-up in team chat first.

| When | Checkpoint | Who hands what to whom |
|---|---|---|
| Thu 23:00 | Data on S3 + DynamoDB, snapshots collecting | M1 → M2 (CSVs), M1 → M3 (tables filled) |
| Fri 13:00 | Forecast metrics | M2 → all |
| Fri 23:00 | `sim/results.json`, SageMaker endpoint | M2 → M3 (endpoint name), M2 → M4 (results) |
| Sat 12:00 | Deployed API + Cognito IDs + demo logins | M3 → M4 |
| Sat 20:00 | Full loop on Amplify URL | M4 → all |
| Sat 23:00 | **Feature freeze** | all |
| Sun 21:00 | **Submitted** | M4 |

---

## Risks and fallbacks

| Risk | Fallback | Switch |
|---|---|---|
| DUSIB blocks or changes its site | Replay from S3 snapshot + overnight snapshots | `DUSIB_REPLAY=true` |
| Too little history for per-shelter ML | One global model; still compare to baseline | (design default) |
| SageMaker endpoint fails while recording | Local model / heuristic in Lambda | `USE_SAGEMAKER=false` |
| cedarpy won't build | Container build from day 1; worst case Cedar in its own small Lambda | `--use-container` |
| OpenSearch cost/setup time | In-memory geo filter; Docker locally; domain only Sat–Sun | empty `OpenSearchEndpoint` |
| CORS / auth trouble on deploy day | Fix B6 on Fri, not Sat | n/a |
| Geocoding errors | Hand-fix largest shelters; mark unverified on map | `geocode` column |
| Tonight isn't a cold night | Synthetic cold profile in Weather table, stated in video | `seed_demo.py --cold-wave` |
| Running out of time | Cut extras (OSRM, WebSocket, Hindi, voice notes, retraining, multi-city). **Never cut the simulation.** | n/a |

---

## Final submission checklist

- [ ] AWS Builder Center student verification complete
- [ ] Repo public; README with setup steps, screenshots, architecture diagram, demo logins
- [ ] `docs/WRITEUP.md` complete: problem, sources, user, how it works, AWS, results, ethics, limitations
- [ ] Video under 3:00: what it does, who it's for, where AWS fits
- [ ] Video says: shelter data is real, rescue reports are synthetic
- [ ] Live link works in a private window
- [ ] Numbers in video = numbers in write-up = `sim/results.json` + `ml/metrics.json`
- [ ] All sources (NHRC, NCRB, parliamentary answer, DUSIB) linked and quoted exactly
- [ ] Submitted before 21:00 Sunday; confirmation saved
- [ ] OpenSearch domain + SageMaker endpoint scheduled for deletion
