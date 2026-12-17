# ShelterPulse

**Cold-wave rescue triage for night-shelter outreach teams.**
DUSIB tells you where the beds are. ShelterPulse tells the night coordinator **who to rescue first,
which team to send, and which shelter will actually have a bed.**

Built for WeMakeDevs x AWS Winter Hacks (Dec 17-20, 2026).

## Team and ownership

| Member | Role | Owns (folders) | Branch prefix |
|---|---|---|---|
| M1 | Data engineer | `src/shelterpulse/dusib.py`, `weather.py`, `scripts/`, `data/` | `data/` |
| M2 | ML engineer | `ml/`, `sim/`, `src/handlers/forecast_batch.py` | `ml/` |
| M3 | Backend / cloud | `template.yaml`, `src/handlers/api.py`, `scoring.py`, `optimiser.py`, `authz.py`, `policies/`, `opensearch_client.py` | `api/` |
| M4 | Frontend + story | `frontend/`, `docs/WRITEUP.md`, `docs/VIDEO_SCRIPT.md`, architecture diagram | `ui/` |

Full task board: [`TASKS.md`](TASKS.md). Interfaces between members: [`docs/CONTRACTS.md`](docs/CONTRACTS.md).
**Read CONTRACTS.md first.** It lets all four people build in parallel against fake data.

## Architecture

```
SAM schedule (30 min) -> Lambda ingest_dusib -> S3 raw + DynamoDB Shelters/Snapshots
SAM schedule (30 min) -> Lambda ingest_weather -> DynamoDB Weather
SAM schedule (30 min) -> Lambda forecast_batch -> SageMaker AI endpoint -> Shelters.forecast + OpenSearch
Amplify (React) --Cognito JWT--> API Gateway (HTTP) -> Lambda api
    /reports  /queue  /dispatch/plan  /dispatch/confirm  /my/assignments
    /assignments/{id}/status  /shelters  /sim/compare  /audit
    uses: scoring.py, optimiser.py, OpenSearch geo search, Cedar (authz.py)
```

AWS tools used (all from the hackathon list): Lambda, API Gateway, S3, DynamoDB, SageMaker AI,
OpenSearch, Cedar, Cognito, Amplify, SAM CLI, LocalStack.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
make test                      # unit tests (scoring, optimiser, Cedar, parser)

# local AWS
localstack start -d
make local-deploy              # samlocal build + deploy

# real AWS (ap-south-1)
make build && make deploy      # first time: sam deploy --guided

# frontend
cd frontend && npm install && cp .env.example .env && npm run dev
```

## Git workflow

- `main` is protected. Work on `data/...`, `ml/...`, `api/...`, `ui/...` branches.
- Small PRs, 1 review from any teammate, CI must be green.
- Syncs: **10:00, 18:00, 23:00 IST** (15 min each): what's done, what's blocked, contract changes.
- Changing anything in `docs/CONTRACTS.md` needs a heads-up in the team chat first.

## Data honesty

Shelter data is real (fetched from DUSIB's public occupancy report and credited).
Rescue reports in the demo are **synthetic** and labelled as such.
We store no names, photos or phone numbers of people reported, and nothing from shelter contact fields.
