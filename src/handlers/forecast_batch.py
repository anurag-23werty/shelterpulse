"""Scheduled every 30 min: forecast free beds tonight for every shelter.  OWNER: M2
Writes Shelter.forecast {p10, p50, p90} (FREE BEDS) and re-indexes OpenSearch.
USE_SAGEMAKER=true calls the endpoint; otherwise, or if the call fails, the bundled model.json runs here.
Shelters with no report in the last 7 nights get 0 free beds and basis "no_recent_report": never send a team there.
"""
import datetime as dt
import json
import boto3
from shelterpulse import config, features, forecast_model, weather
from shelterpulse.ddb import scan_all, table, to_ddb
from shelterpulse.opensearch_client import index_shelters

NEVER_REPORTED_HOURS = 999.0


def features_for(shelter, nightly_by_point, night):
    located = shelter.get("lat") is not None
    nightly = nightly_by_point.get(weather.nearest_point(shelter["lat"], shelter["lon"]) if located else "central", {})

    def temp(d):
        return nightly.get(d.isoformat(), {}).get("min_app_temp")
    history = {h["date"]: h["night_occ"] for h in shelter.get("history_7d", [])}
    return features.build(shelter.get("capacity"), shelter.get("purpose", "other"), history, night,
                          temp(night), temp(night - dt.timedelta(days=1)))


def _sagemaker(rows):
    clean = [{k: None if v != v else v for k, v in r.items()} for r in rows]   # NaN is not valid JSON
    resp = boto3.client("sagemaker-runtime").invoke_endpoint(
        EndpointName=config.SAGEMAKER_ENDPOINT, ContentType="application/json", Accept="application/json",
        Body=json.dumps(clean))
    return [(p["p10"], p["p50"], p["p90"]) for p in json.loads(resp["Body"].read())]


def predict_occupancy(rows):
    """[(p10, p50, p90)] head counts, plus which model produced them."""
    if not rows:
        return [], "none"
    if config.USE_SAGEMAKER and config.SAGEMAKER_ENDPOINT:
        try:
            return _sagemaker(rows), "sagemaker"
        except Exception as e:  # the night must go on: same model, run locally
            print("SageMaker failed, using bundled model:", repr(e))
    model = forecast_model.load()
    return [forecast_model.predict(model, r) for r in rows], "local"


def staleness_hours(shelter, now):
    at = shelter.get("last_reported_at")
    if not at:
        return NEVER_REPORTED_HOURS
    return max(0.0, (now - dt.datetime.fromisoformat(at)).total_seconds() / 3600)


def handler(event, context):
    now = dt.datetime.now(dt.timezone.utc)
    night = weather.night_of(now)
    shelters = scan_all("shelters")
    nightly = {w["point"]: weather.nightly(w["hours"]) for w in scan_all("weather")}
    feats = [features_for(s, nightly, night) for s in shelters]
    occupancy, source = predict_occupancy([f for f in feats if f])
    occupancy = iter(occupancy)
    t = table("shelters")
    for s, f in zip(shelters, feats):
        beds = forecast_model.free_beds(s.get("capacity"), next(occupancy)) if f else {"p10": 0, "p50": 0, "p90": 0}
        s["forecast"] = {**beds, "basis": "model" if f else "no_recent_report",
                         "night": night.isoformat(), "updated_at": now.isoformat()}
        s["stale_hours"] = round(staleness_hours(s, now), 1)
        t.update_item(Key={"shelter_code": s["shelter_code"]}, UpdateExpression="SET forecast=:f, stale_hours=:h",
                      ExpressionAttributeValues=to_ddb({":f": s["forecast"], ":h": s["stale_hours"]}))
    return {"shelters": len(shelters), "forecasted": sum(f is not None for f in feats), "model": source,
            "night": night.isoformat(), "indexed": index_shelters(shelters)}
