# REFUAR system design

## Scope and safety boundary

REFUAR is a mobile-first emergency shelter coordination prototype for displaced people, shelter operators, and NGOs. The hackathon demo uses **simulated Mumbai flood shelters**. It does not verify road safety, reserve beds, dispatch responders, or claim live government data. A shelter's available spaces are `max(0, totalCapacity - occupied)`. Show `lastUpdated`, `verified`, and a stale badge when the update is over six hours old. Users should confirm conditions with local authorities before travel.

## Architecture

```mermaid
flowchart LR
  C[Citizen PWA] -->|GET shelters; POST recommend| G[API Gateway HTTP API]
  O[Operator PWA] -->|Cognito JWT; PATCH shelter/resources| G
  N[NGO PWA] -->|Cognito JWT; GET alerts/analytics; POST summary| G
  G --> L[Python Lambda]
  L --> D[(DynamoDB Shelters)]
  L --> M[Deterministic matching and alerts]
  L -.optional summary.-> B[Amazon Bedrock Converse]
  A[AWS Amplify Hosting] --> C & O & N
```

The React/Vite frontend can be hosted on Amplify. API Gateway routes to one Lambda. DynamoDB stores shelter status, capacity, facilities, supplies, update time, owner subject, and version. Cognito groups are `operator` and `ngo`; API Gateway validates JWTs on private routes. Public shelter discovery and recommendations need no account. The Lambda checks group membership and verifies that an operator's Cognito `sub` equals the shelter's `operatorSub`. The deployment template is [refuar-template.yaml](refuar-template.yaml); the legacy `template.yaml` belongs to ShelterPulse and is not the REFUAR stack.

## Data model and consistency

The `Shelters` table has partition key `shelterId` (string), on-demand billing, and point-in-time recovery. Each item has `name`, `latitude`, `longitude`, `totalCapacity`, `occupied`, `status`, `facilities`, `resources`, `verified`, `lastUpdated`, `version`, and `operatorSub`. Allowed status values are `OPEN`, `FULL`, `CLOSED`. The demo seed omits `operatorSub`; set it to an assigned Cognito user's `sub` before a real operator can edit. `availableCapacity` is derived, never stored.

Operator PATCH requests include the version last read. Lambda validates the update and uses a DynamoDB conditional write (`version = :old`), increments version, and updates `lastUpdated` atomically. A conflict returns 409; the UI must refresh and retry. Capacity cannot be negative or exceed total capacity. This prevents two operators from silently overwriting one another. Resource updates accept nonnegative integer quantities. An operator can edit only its assigned shelter. An NGO cannot edit shelters.

## API contract

All responses are JSON. The deployed base URL comes from the SAM `ApiUrl` output. Public routes have no JWT; private routes require an ID token issued by the configured Cognito user pool. No personally identifying details are stored for citizens.

| Method | Path | Access | Request | Response |
| --- | --- | --- | --- | --- |
| GET | `/shelters` | Public | None | Shelter array with computed capacity and freshness |
| GET | `/shelters/{id}` | Public | None | Shelter object or 404 |
| POST | `/recommend` | Public | `familySize`, `latitude`, `longitude`, `requiredFacilities` | `recommendations` array |
| PATCH | `/shelters/{id}` | Assigned operator | `version`, `occupied` and/or `status` | Updated shelter or 409 |
| PATCH | `/shelters/{id}/resources` | Assigned operator | `version`, `resources` | Updated shelter or 409 |
| GET | `/alerts` | NGO | None | Resource alert array |
| GET | `/analytics` | NGO | None | Open shelter, available space, alert counts |
| POST | `/summary` | NGO | Empty object | Structured alerts and summary text |

Example matching request:

```json
{"familySize":4,"latitude":19.076,"longitude":72.8777,"requiredFacilities":["wheelchairAccessible"]}
```

Status codes: 400 invalid request, 401 unauthenticated, 403 unauthorized, 404 missing shelter or route, 409 stale version, 500 internal failure with request ID. API Gateway may return its own 401 before Lambda. The UI polls every ten seconds while online; this is a demo refresh interval, not a guaranteed propagation SLA.

## Matching and ML/AI APIs

The mandatory matcher is **deterministic**. First reject any shelter that is not `OPEN`, has fewer spaces than `familySize`, or lacks a required facility. Rank remaining shelters by a transparent 0–100 score: distance 30%, available capacity 30%, facility coverage 25%, update freshness 15%. Distance is Haversine straight-line distance, scaled to 25 km; it is not a route or travel-time estimate. Capacity is scaled against at least 20 spaces or five times group size. Freshness reaches zero after 24 hours. Show the score, distance, available spaces, and last update. Stale eligible entries remain visible with a warning; a production policy should define when to hide them.

The ML API is intentionally small: `POST /recommend` calls deterministic code in Lambda, not a hosted model. `POST /summary` builds shortage alerts first, then optionally calls Amazon Bedrock's `Converse` API when `BedrockModelId` is configured and model access is granted. It sends only structured alert facts and instructs the model not to invent capacity, supplies, or routes. If Bedrock fails, a rules summary is returned with `generatedBy: rules`. The returned `alerts` array remains the source of truth; generated prose is advisory. No SageMaker model is part of REFUAR's P0 workflow.

## Shortage rules

Prototype thresholds are two litres of water, one food serving, and one blanket per current occupant. Values below threshold produce a warning; below half threshold produce a critical alert. These are demo rules to exercise coordination, not validated humanitarian standards. The NGO dashboard shows exact current quantity, deficit, and threshold so staff can review the alert.

## Frontend, offline behavior, and accessibility

Three views share one React app: citizen finder, operator editor, NGO dashboard. The citizen view uses large controls, clear status and freshness labels, responsive layout, a map, and text cards. OpenStreetMap tiles require network access. Demo mode uses the simulated dataset in local storage so operator changes propagate to the other views in the same browser. Real API mode displays the last successful shelter list when offline, with its fetch time and an explicit stale warning; it must never imply the cached data is live. Passwords are handled by Cognito, never stored by REFUAR.

## Deployment and operations

Deploy `refuar-template.yaml` with SAM, passing `AllowedOrigin` as the exact Amplify origin. Set frontend `VITE_API_URL`, `VITE_USER_POOL_ID`, `VITE_USER_POOL_CLIENT_ID`, and `VITE_USE_MOCK=false`. Seed simulated data with `SHELTERS_TABLE=<stack output> python scripts/seed_refuar.py`. Create Cognito users/groups and assign `operatorSub` on each managed shelter. Enable Bedrock only after confirming model access and cost; leave the parameter blank for the core demo. Set an AWS budget alert in the account before deployment. Do not commit credentials. CloudWatch Lambda logs and API Gateway metrics provide initial diagnostics. Deleting the demo stack and hosted app ends charges; retain or export evidence first.

## Validation and limits

Test the full story: family of four requiring wheelchair access sees an eligible shelter; operator marks it full; next recommendation excludes it; NGO sees the shortage list and a grounded summary. Unit tests cover hard filters, rank order, and alerts. Measure finding time and update propagation rather than claim the targets are achieved. The simulated dataset contains 20 shelters, including 15 deterministic variants generated by `scripts/expand_refuar_demo.py`; these are illustrative and require field review before any real use. Do not present this prototype as an operational emergency service.

AWS implementation references: [SAM route authorization](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-property-function-httpapifunctionauth.html), [DynamoDB conditional updates](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.ConditionExpressions.html), and [Bedrock Converse](https://docs.aws.amazon.com/bedrock/latest/userguide/conversation-inference.html).
