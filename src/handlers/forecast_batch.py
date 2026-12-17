"""Scheduled every 30 min: forecast free beds tonight for every shelter.  OWNER: M2
Writes Shelter.forecast {p10, p50, p90} (FREE BEDS) and re-indexes OpenSearch.
"""
import datetime as dt
import json
import boto3
from shelterpulse import config, weather
from shelterpulse.ddb import scan_all, table, to_ddb
from shelterpulse.opensearch_client import index_shelters


def features_for(shelter, wx_min_app_temp):
    """TODO(M2): must match ml/build_dataset.py feature columns exactly."""
    hist = [h["night_occ"] for h in shelter.get("history_7d", []) if h.get("night_occ") is not None]
    lag1 = hist[-1] if hist else 0
    mean7 = sum(hist) / len(hist) if hist else 0
    return {"capacity": shelter.get("capacity") or 0, "lag_1": lag1, "roll_mean_7": mean7,
            "min_app_temp": wx_min_app_temp}


def predict_occupancy(feats):
    """Returns (p10, p50, p90) OCCUPANCY."""
    if config.USE_SAGEMAKER and config.SAGEMAKER_ENDPOINT:
        rt = boto3.client("sagemaker-runtime")
        resp = rt.invoke_endpoint(EndpointName=config.SAGEMAKER_ENDPOINT,
                                  ContentType="application/json", Body=json.dumps([feats]))
        p = json.loads(resp["Body"].read())[0]
        return p["p10"], p["p50"], p["p90"]
    # Fallback heuristic until the model is ready (TODO(M2): load local model.joblib here)
    base = feats["roll_mean_7"] or feats["lag_1"]
    cold_boost = max(0.0, (10 - feats["min_app_temp"]) * 0.03) * base
    mid = base + cold_boost
    return max(0, mid * 0.8), mid, mid * 1.25


def staleness_hours(shelter, now):
    d = shelter.get("last_report_date")
    if not d:
        return 72.0
    last = dt.datetime.fromisoformat(d + "T23:00:00+05:30")
    return max(0.0, (now - last).total_seconds() / 3600)


def handler(event, context):
    now = dt.datetime.now(dt.timezone.utc)
    shelters = scan_all("shelters")
    wx = {w["point"]: w for w in scan_all("weather")}
    t, done = table("shelters"), []
    for s in shelters:
        if s.get("lat") is not None and wx:
            w = wx.get(weather.nearest_point(s["lat"], s["lon"]))
            min_app = min(h["app_temp"] for h in w["hours"][:24]) if w else 8.0
        else:
            min_app = 8.0
        o10, o50, o90 = predict_occupancy(features_for(s, min_app))
        cap = s.get("capacity") or 0
        stale = staleness_hours(s, now)
        widen = 1 + stale / 12.0
        half = (o90 - o10) / 2 * widen
        fc = {"p10": int(max(0, cap - (o50 + half))), "p50": int(max(0, cap - o50)),
              "p90": int(max(0, cap - max(0, o50 - half))), "updated_at": now.isoformat()}
        t.update_item(Key={"shelter_code": s["shelter_code"]},
                      UpdateExpression="SET forecast=:f, stale_hours=:h",
                      ExpressionAttributeValues=to_ddb({":f": fc, ":h": round(stale, 1)}))
        s["forecast"], s["stale_hours"] = fc, stale
        done.append(s)
    indexed = index_shelters(done)
    return {"forecasted": len(done), "indexed": indexed}
