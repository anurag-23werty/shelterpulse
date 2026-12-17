"""Scheduled every 30 min: Open-Meteo forecast per Delhi point -> DynamoDB.  OWNER: M1"""
import datetime as dt
from shelterpulse import weather
from shelterpulse.ddb import table, to_ddb


def handler(event, context):
    t = table("weather")
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    for name, (lat, lon) in weather.POINTS.items():
        t.put_item(Item=to_ddb({"point": name, "lat": lat, "lon": lon, "updated_at": now,
                                "hours": weather.forecast(lat, lon)}))
    return {"points": len(weather.POINTS)}
