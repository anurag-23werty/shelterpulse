"""Open-Meteo, hourly -> nightly. Recent nights per district; past winters for one central point.  OWNER: M1"""
import datetime as dt
import json
from shelterpulse import weather

VARS_PAST = "temperature_2m,apparent_temperature,wind_speed_10m,precipitation"
RECENT_DAYS = 45


def recent(fetcher, max_age_h):
    names = list(weather.POINTS)
    f = fetcher.get("weather", "recent", "https://api.open-meteo.com/v1/forecast", ext="json", expect=(b'"hourly"',), max_age_h=max_age_h, params={
        "latitude": ",".join(str(weather.POINTS[n][0]) for n in names),
        "longitude": ",".join(str(weather.POINTS[n][1]) for n in names),
        "hourly": weather.VARS, "past_days": RECENT_DAYS, "forecast_days": 2, "timezone": "UTC"})
    return [{"date": d, "point": name, **n} for name, res in zip(names, json.loads(f.text()))
            for d, n in sorted(weather.nightly(weather.to_hours(res["hourly"])).items())]


def winter(fetcher, season):
    """(nightly summary, feels-like by hour 22:00-08:00) for one past winter. Never changes, so a stored copy of any age is used."""
    y, (lat, lon) = int(season[:4]), weather.POINTS["central"]
    f = fetcher.get("weather", season, "https://archive-api.open-meteo.com/v1/archive", ext="json", expect=(b'"hourly"',),
                    max_age_h=float("inf"), params={"latitude": lat, "longitude": lon, "start_date": f"{y}-10-15",
                                                    "end_date": f"{y + 1}-04-15", "hourly": VARS_PAST, "timezone": "UTC"})
    h = json.loads(f.text())["hourly"]
    hours = weather.to_hours({**h, "visibility": [None] * len(h["time"])})
    late = {}
    for x in hours:
        t = dt.datetime.fromisoformat(x["ts"]).replace(tzinfo=dt.timezone.utc).astimezone(weather.IST)
        if t.hour >= 22 or t.hour < 8:       # stamps fall on the half hour in IST
            late.setdefault(weather.night_of(t).isoformat(), []).append(x["app_temp"])
    return weather.nightly(hours), late
