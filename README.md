# REFUAR — Find Refuge. Find Safety.

Connecting people in crisis to safe shelter when it matters most. REFUAR is a mobile-first prototype for AWS Winter Hacks by WeMakeDevs. Citizens find suitable shelters, operators update capacity and supplies, and NGOs see resource shortages. The demo uses **simulated data**, not an operational emergency feed.

## What is implemented

- Citizen shelter map, facilities and group-size filters, deterministic recommendations, freshness labels, and cached shelter fallback.
- Operator capacity, status, and resource editor with versioned API updates and shelter ownership checks.
- NGO shortage dashboard, analytics, and rules summary with optional Bedrock wording.
- AWS SAM template for API Gateway, Lambda, DynamoDB, Cognito groups, and optional Bedrock access.

The original ShelterPulse dispatch prototype remains in `src/shelterpulse/`, `template.yaml`, and older `docs/` files. **REFUAR uses `src/refuar/`, `src/handlers/refuar_api.py`, `refuar-template.yaml`, and [sysdesgn.md](sysdesgn.md).** The older prototype is not the deployed REFUAR architecture.

## Run the demo

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

The example env enables demo mode. Open the local Vite URL. In the citizen view, choose a group of four and wheelchair access. In the operator view, mark the first recommended shelter `FULL`; return to the citizen view and observe the recommendation change. The NGO view shows supply shortages. Demo edits persist in this browser's local storage. The map basemap needs network access.

## Deploy AWS backend

```powershell
sam build --template-file refuar-template.yaml
sam deploy --guided --template-file refuar-template.yaml --parameter-overrides AllowedOrigin=https://YOUR-APP.amplifyapp.com
```

Use stack outputs for `VITE_API_URL`, `VITE_USER_POOL_ID`, and `VITE_USER_POOL_CLIENT_ID` in `frontend/.env`, and set `VITE_USE_MOCK=false`. Seed simulated shelters with `SHELTERS_TABLE` set to the output table name, then run `python scripts/seed_refuar.py`. Create Cognito users in the `operator` or `ngo` group. Set an operator's Cognito `sub` as `operatorSub` on their assigned shelter record. Configure Amplify Hosting with `frontend/amplify.yml`. Keep Bedrock model ID empty unless model access and cost are verified.

See [system design](sysdesgn.md) for API payloads, matching rules, AWS architecture, authorization, consistency, limitations, and deployment details.
