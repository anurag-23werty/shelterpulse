![REFUAR: find a free bed on a cold night in Delhi](docs/images/banner.png)

Delhi has 383 government night shelters. Each one reports how many people slept there, but the report comes out the next morning. At 11 PM, when someone is sleeping on the pavement, nobody can look up which shelter still has a bed.

REFUAR forecasts the free beds in each shelter for tonight. People use it to find a place to sleep. Rescue teams use it to decide who to reach first, and where to take them.

**[Open the live site](https://main.d6xaqi5ya3te4.amplifyapp.com)**. Searching for a shelter needs no login.

![Find shelter: the nearest night shelters with the beds expected to be free](docs/images/find-shelter.png)

## Who uses it

| | What they can do |
|---|---|
| **Anyone** | Enter how many people need a bed, see the nearest suitable shelters, and get directions |
| **NGOs** | See which districts are running out of beds and which shelters have stopped reporting |
| **Rescue coordinators** | Record a call, see why it is urgent, and send the right team to a shelter with space |
| **Field teams** | See only their own jobs, and update each one from accepted to placed |

<details>
<summary>See the rescue and NGO screens</summary>

**Rescue operations.** The calls shown here are sample data.

![Rescue operations overview with a map of calls and shelters](docs/images/rescue-operations.png)

**NGO dashboard**

![NGO dashboard with expected free beds by district](docs/images/ngo-dashboard.png)

</details>

## How it works

1. **Collect.** Every 30 minutes, REFUAR reads the occupancy report from the Delhi Urban Shelter Improvement Board (DUSIB) and the weather forecast from Open-Meteo.
2. **Forecast.** A LightGBM model predicts a low, middle and high number of free beds for each shelter. A shelter that has not reported for 7 nights counts as having none.
3. **Rank.** Every rescue call gets a score from 0 to 100, based on vulnerability, cold, waiting time, cover and repeat sightings. The coordinator can see each part of the score.
4. **Match.** Unsuitable shelters are ruled out first. For example, a group that includes a man is never sent to a women's shelter. Teams, calls and shelters are then matched together to cut travel time and reach urgent calls first.
5. **Place.** The coordinator confirms the plan and the beds are held. The team updates the job on the way, and every action is logged.

## Architecture

![REFUAR architecture on AWS, with eight numbered steps from data collection to rescue](docs/images/architecture.png)

The public site and the rescue system have separate APIs and permissions. The public API can read the real shelter records but cannot change them.

If SageMaker is unavailable, the forecast function runs its own copy of the same model. If the DUSIB page changes or fails, the last good report stays in place.

| Part | Built with |
|---|---|
| Website | React, TypeScript, MapLibre |
| Backend | Python 3.12 on AWS Lambda, deployed with AWS SAM |
| Forecast | LightGBM, hosted on Amazon SageMaker |
| Team matching | SciPy, using the Hungarian algorithm |
| Access and shelter rules | Amazon Cognito and Cedar |

## Results

**Dispatch.** We simulated 321 winter nights with 14 rescue teams, comparing REFUAR with teams that each cover only their own area, as they do today.

| | Own area | REFUAR |
|---|--:|--:|
| Average wait for a high-priority call | 24.2 min | **14.3 min** |
| High-priority calls that wait over 30 minutes | 23% | **12%** |
| People given a bed each night | 75 | **83** |
| Trips to a shelter that was already full, each night | 4.6 | **2.4** |

The nightly totals and temperatures are real. DUSIB does not publish individual calls, so those were reconstructed.

**Forecast.** Over 7 test nights, the model was off by 1.54 people per shelter on average. Assuming tonight will match the last report was off by 1.61.

## Limits

- **A forecast is not a live count.** Beds can fill at any time, so call ahead when it matters.
- **Late reports make it weaker.** When a shelter's last report was late, the actual count fell inside the predicted range only 48% of the time, compared with 80% overall.
- **Some locations are approximate.** For 140 shelters, the position comes from a nearby landmark.
- **Travel times are estimates.** They use straight-line distance, not live traffic.
- **The Operator page uses simulated shelters.** It shows how staff could update beds and supplies.

REFUAR is a prototype and is not run by DUSIB. In an emergency, call 112.

## Run it on your computer

You need Node.js 20 or later. This starts the website with sample data, so you don't need an AWS account.

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Run the backend tests with Python 3.12:

```bash
pip install -r src/requirements.txt pytest boto3 "moto[dynamodb,s3]"
pytest -q
```

<details>
<summary>Deploy it to AWS</summary>

You need the AWS CLI, the SAM CLI and Python 3.12. Both stacks must be in the same region. The first deploy uses the region in `samconfig.toml`.

**1. Deploy the rescue backend.** It creates the staff logins and the shelter table.

```bash
sam build
sam deploy --parameter-overrides UseSageMaker=false
aws cloudformation describe-stack-resource --stack-name shelterpulse \
  --logical-resource-id Shelters --query StackResourceDetail.PhysicalResourceId
SHELTERS_TABLE=<table name> python scripts/load_shelters.py
```

Live reports, weather and forecasts begin with the next 30-minute run.

**2. Deploy the public backend.** Use the pool and client IDs printed by step 1.

```bash
sam build -t refuar-template.yaml
sam deploy --stack-name refuar --parameter-overrides \
  AllowedOrigin=http://localhost:5173,https://<your site> \
  SharedUserPoolId=<pool ID> SharedUserPoolClientId=<client ID> \
  NightSheltersTable=<table name>
```

**3. Build the website.** In `frontend/.env`, set:

| Variable | Value |
|---|---|
| `VITE_API_URL` | `ApiUrl` from the `refuar` stack |
| `VITE_RESCUE_API_URL` | `ApiUrl` from the `shelterpulse` stack |
| `VITE_USER_POOL_ID` | The pool ID |
| `VITE_USER_POOL_CLIENT_ID` | The client ID |
| `VITE_USE_MOCK` | `false` |

Run `npm run build`, then upload the contents of `frontend/dist` to AWS Amplify Hosting.

**4. Add staff.** Create users in Amazon Cognito and put each one in a group: `coordinator`, `field_team`, `ngo` or `operator`. Field team members also need `custom:team` set to their team, such as `team_1`.

**5. Host the model on SageMaker (optional).** Without this, the forecast runs inside Lambda. The container image in `ml/host_model.py` is for the Sydney region.

```bash
python ml/host_model.py --role <SageMaker role ARN> --bucket <bucket>
sam build
sam deploy --parameter-overrides UseSageMaker=true SageMakerEndpoint=shelterpulse-forecast
```

</details>

## Find your way around

| Folder | What is in it |
|---|---|
| `frontend/` | The website |
| `src/handlers/` | The Lambda functions |
| `src/shelterpulse/` | Forecast, scoring, matching and access rules |
| `src/refuar/` | Public shelter search and NGO dashboard |
| `pipeline/` | Downloads and checks the source data |
| `ml/`, `sim/` | Model training and the dispatch simulation |

Some code and AWS resources still use ShelterPulse, the project's earlier name.

Read more: [data sources and their limits](docs/DATA.md) and [API formats](docs/CONTRACTS.md).

## Data and credits

Shelter data is from [DUSIB](https://www.delhishelterboard.in/). Weather is from [Open-Meteo](https://open-meteo.com/). Maps are © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors.

REFUAR does not ask for or store names, phone numbers or photos of the people it helps. Staff contact details are removed from DUSIB reports before they are saved.
