# Task board (tick as you go)

Deadline rule: **feature freeze Sat 23:00, submit Sun 21:00.**

## M1 - Data engineer
### Thu (tonight)
- [ ] Confirm the main report is plain HTML (Chrome F12 -> Network -> Fetch/XHR)
- [ ] Fix `parse_report()` in `src/shelterpulse/dusib.py` against the real page; run `pytest tests/test_dusib_parser.py`
- [ ] `python scripts/backfill_dusib.py` -> `data/shelters.csv`, `data/history.csv`, `data/demo_snapshot.html`
- [ ] Check if detail pages' Google Map link contains lat/lon; else `python scripts/geocode.py`
### Fri
- [ ] `python scripts/fetch_weather_history.py` -> `data/weather_daily.csv` (for M2)
- [ ] Hand-fix coordinates of the 40 largest shelters
- [ ] `ingest_dusib` + `ingest_weather` working on LocalStack, then on AWS (with M3)
### Sat
- [ ] `scripts/seed_demo.py`: demo night (teams, reports) into DynamoDB
- [ ] Replay mode: env `DUSIB_REPLAY=true` reads `data/demo_snapshot.html`
### Sun
- [ ] Data section of write-up + sources list

## M2 - ML engineer
### Thu
- [ ] Read CONTRACTS.md (Forecast object). Start `ml/build_dataset.py` with fake CSVs in the M1 format
### Fri
- [ ] Real dataset -> `ml/train.py` quantile models (P10/P50/P90), `ml/evaluate.py` vs baseline (MAE, coverage)
- [ ] `sim/simulate_night.py` + `sim/compare.py` (FCFS vs nearest vs ShelterPulse, 50 nights)
- [ ] SageMaker training job + serverless endpoint (`ml/sagemaker_job.py`)
### Sat
- [ ] `forecast_batch` Lambda writes forecasts to DynamoDB + OpenSearch (with M3)
- [ ] Fallback: local model path behind `USE_SAGEMAKER=false`
- [ ] Export `sim/results.json` for the dashboard chart (M4)
### Sun
- [ ] Results section of write-up: forecast metrics + simulation chart PNG

## M3 - Backend / cloud
### Thu
- [ ] AWS account, budget alert $20, region ap-south-1; `sam build --use-container` works
- [ ] `make test` green in CI
### Fri
- [ ] API routes in `src/handlers/api.py` against DynamoDB (LocalStack first)
- [ ] Cedar policies + tests (`tests/test_authz.py`), scoring + optimiser wired to `/queue` and `/dispatch/plan`
- [ ] Cognito user pool + groups deployed, demo users created
### Sat
- [ ] OpenSearch domain (t3.small.search, single node) + `shelters` index + geo search
- [ ] Audit log, `/sim/compare` serving M2's results
- [ ] Full deploy to AWS; give M4 the API URL + Cognito IDs
### Sun
- [ ] Architecture section of write-up; teardown plan

## M4 - Frontend + story
### Thu
- [ ] `cd frontend && npm install && npm run dev`; build against **mock data** (`src/mock.ts`)
- [ ] Draft `docs/VIDEO_SCRIPT.md` voice-over
### Fri
- [ ] Coordinator console: map (MapLibre), queue with score breakdown, plan-dispatch panel
- [ ] Field-team phone view
### Sat
- [ ] Switch from mock to real API + Cognito login; Amplify Hosting connected to repo
- [ ] Simulation tab (Recharts), audit tab, dark "night ops" theme polish
### Sun
- [ ] Record video (12:00-16:00), architecture diagram, README screenshots, submit by 21:00
