# REFUAR: finding a free bed on a cold night in Delhi

[Live site](https://main.d6xaqi5ya3te4.amplifyapp.com) | [Source code](https://github.com/anurag-23werty/shelterpulse)

REFUAR forecasts how many beds will be free tonight in each of Delhi's night shelters. The public uses it to find a place to sleep. Rescue coordinators use it to decide who to reach first, which team to send and where to take them.

## The problem

India's National Human Rights Commission, citing National Crime Records Bureau data, says 3,639 people reportedly died from exposure to cold waves between 2019 and 2023 [1]. It names homeless people among those most at risk.

Delhi already does a lot. The Delhi Urban Shelter Improvement Board (DUSIB) lists 383 night shelters, including temporary winter tents [4]. It sends out rescue teams on winter nights from 10 PM to 4 AM [2]. Its Rain Basera app shows nearby shelters and lets people report someone sleeping outside [3].

The gap is knowing where there is space. A shelter's count for a night is reported the next morning, so during the night the newest figure is already a day old. A team can drive someone across the city and find the shelter full.

REFUAR does not replace those services. It adds the missing step: a forecast of tonight's space, and a plan that uses it.

## Who it is for

- **Someone who needs a bed, or a person helping them.** They see nearby shelters that suit the group, with no login.
- **The night coordinator.** They see every waiting call in order of urgency and get a plan to review.
- **The field team.** They see only their own jobs, with the pickup point and the shelter.
- **NGOs.** They see which districts are filling up and which shelters have stopped reporting.

## How it works

**Forecast.** Every 30 minutes, REFUAR collects DUSIB's occupancy report and the weather. A LightGBM model predicts a low, middle and high number of free beds for each shelter. Dispatch plans use the low number first, so a team is sent where a bed is very likely. A shelter that has not reported for 7 nights counts as having no beds.

**Priority.** Each call is scored from 0 to 100. The score is a fixed formula, not a black box, and the coordinator sees every part of it.

| Factor | Most points |
|---|--:|
| Vulnerability, such as age, illness or a child in the group | 35 |
| How cold it feels | 30 |
| Time waiting | 15 |
| Lack of cover | 12 |
| Seen there before | 8 |

If someone is unwell and it feels colder than 4°C, the call goes straight to 100.

**Shelter rules.** Cedar, the open-source policy engine from AWS, checks every match. A group that includes a man cannot be sent to a women's shelter, and a family shelter is only for families. Drug rehabilitation shelters are never used for rescues.

**Matching.** The Hungarian algorithm pairs free teams with calls, balancing driving time against urgency. If no suitable bed is nearby, the call is flagged so the coordinator can contact the control room.

**A person decides.** Nothing is sent until the coordinator reviews and confirms the plan. The beds are then held, the team updates the job, and each action is logged.

## Built on AWS

![REFUAR architecture on AWS](images/architecture.png)

| Service | What it does here |
|---|---|
| Amazon EventBridge | Starts data collection and forecasting every 30 minutes |
| AWS Lambda | Runs all the backend code |
| Amazon SageMaker | Hosts the forecast model on a serverless endpoint |
| Amazon DynamoDB | Stores shelters, forecasts, calls, teams, jobs and the audit log |
| Amazon S3 | Keeps DUSIB's original reports, with staff contacts removed |
| Amazon API Gateway | Serves a public API and a separate rescue API |
| Amazon Cognito | Handles staff sign-in and roles |
| AWS Amplify Hosting | Hosts the website |
| Cedar | Decides which shelters suit a group and which jobs a team can see |
| AWS SAM and CloudFormation | Define both backends as code |

The system has no servers to manage and is built to keep going when something fails. If SageMaker is unavailable, the Lambda function runs its own copy of the model. If DUSIB's page breaks, the last good report stays in place.

## Results

### Dispatch simulation

We simulated 321 winter nights with 14 teams. We compared REFUAR with teams that each cover only their own area, which is how they work today.

| | Own area | REFUAR |
|---|--:|--:|
| Average wait for a high-priority call | 24.2 min | **14.3 min** |
| High-priority calls that wait over 30 minutes | 23% | **12%** |
| People given a bed each night | 75 | **83** |
| Trips to a full shelter each night | 4.6 | **2.4** |

On average, high-priority calls waited 9.9 minutes less (95% interval: 8.4 to 11.7).

Two things drive this. Better matching cuts the waiting time, and the forecast cuts wasted trips. Without the forecast, waiting times were about the same, but trips to full shelters rose to 5.2 a night.

The nightly rescue totals, temperatures, team areas and shelters are real. DUSIB does not publish individual calls, so we reconstructed them from its totals and published surveys. These are simulation results, not a field trial.

### Bed forecast

We tested the model on 7 nights it had not seen, with 1,643 shelter forecasts.

| | REFUAR | Assume tonight matches the last report |
|---|--:|--:|
| Average error per shelter | **1.54 people** | 1.61 people |

The gain in average error is small. The more useful part is the range: the real number fell inside it 79.5% of the time, close to our 80% target. That tells a coordinator how sure to be.

## Privacy and safety

- REFUAR does not ask for names, phone numbers or photos of the people it helps.
- Calls added by a coordinator are set to expire after 7 days.
- DUSIB's pages include staff contact details. These are removed before anything is saved.
- The site tells users that it is a prototype and to call 112 in an emergency.

## What it can't do yet

- **It forecasts, it doesn't count.** A shelter can fill up at any time.
- **Late reports hurt it.** When a shelter's last report was late, the real number fell inside the range only 48% of the time.
- **It has been tested on 7 nights.** A full winter would give a better picture.
- **Travel times are estimates** based on straight-line distance, not traffic.
- **140 shelter locations are approximate,** taken from a nearby landmark.
- **The rescue calls on the live site are sample data,** and the Operator page uses simulated shelters.

## What comes next

1. Show it to DUSIB rescue teams and shelter NGOs, and change it based on what they need.
2. Let shelters update their count during the night, so the system relies less on forecasts.
3. Use real road travel times.
4. Retrain the model automatically as new nights come in.
5. Add Hindi.

## Sources

1. National Human Rights Commission, [press release, 23 October 2025](https://nhrc.nic.in/media/press-release/nhrc,-india-urges-19-states-and-4-ut-administrations-to-take-preventive-measures-to-protect-homeless-and-vulnerable-people-from-cold-waves-during-the-winter), citing the NCRB report *Accidental Deaths and Suicides in India*
2. The Daily Jagran, 15 November 2025, [Delhi's winter plan](https://www.thedailyjagran.com/delhi/delhis-winter-plan-2500-new-beds-15-rescue-teams-and-rain-basera-app-to-protect-homeless-40040270) (rescue team hours)
3. DUSIB, [Rain Basera mobile app](https://delhishelterboard.in/NSC_TEST/PrivacyPolicyRainBaseraRoh.php)
4. DUSIB, [shelter occupancy report](https://www.delhishelterboard.in/occupancy-report/)
5. [Open-Meteo](https://open-meteo.com/) (weather) and [OpenStreetMap](https://www.openstreetmap.org/copyright) (maps)

The data pipeline, survey sources and assumptions are described in [DATA.md](DATA.md).
