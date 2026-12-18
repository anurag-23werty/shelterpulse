"""Open-Meteo weather (free, no key).  OWNER: M1"""
import datetime as dt
import requests

POINTS = {  # approximate district centres
    "central": (28.650, 77.230), "north": (28.720, 77.200), "north_east": (28.690, 77.290),
    "east": (28.630, 77.290), "shahdara": (28.670, 77.290), "new_delhi": (28.610, 77.210),
    "south": (28.530, 77.220), "south_east": (28.560, 77.270), "south_west": (28.580, 77.060),
    "west": (28.650, 77.100), "north_west": (28.720, 77.100),
}
VARS = "temperature_2m,apparent_temperature,wind_speed_10m,visibility,precipitation"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
NIGHT_START, NIGHT_END = 18, 8   # IST hours
MIN_NIGHT_HOURS = 12             # skip nights only partly covered by the data


def to_hours(h):
    """Open-Meteo column arrays (UTC) -> list of hourly dicts, dropping hours without a temperature."""
    return [{"ts": t, "temp": a, "app_temp": b, "wind": c or 0, "visibility": d, "precip": e or 0}
            for t, a, b, c, d, e in zip(h["time"], h["temperature_2m"], h["apparent_temperature"],
                                        h["wind_speed_10m"], h["visibility"], h["precipitation"])
            if a is not None and b is not None]


def forecast(lat, lon, days=3):
    r = requests.get("https://api.open-meteo.com/v1/forecast", timeout=20, params={
        "latitude": lat, "longitude": lon, "hourly": VARS, "past_days": 1, "forecast_days": days, "timezone": "UTC"})
    r.raise_for_status()
    return to_hours(r.json()["hourly"])


def night_of(t):
    """The night a moment belongs to: from noon IST until noon the next day."""
    return (t.astimezone(IST) - dt.timedelta(hours=12)).date()


def nightly(hours):
    """{ISO date D: weather for the night 18:00 D -> 08:00 D+1 IST}."""
    groups = {}
    for h in hours:
        t = dt.datetime.fromisoformat(h["ts"]).replace(tzinfo=dt.timezone.utc).astimezone(IST)
        if t.hour >= NIGHT_START or t.hour < NIGHT_END:
            groups.setdefault(night_of(t).isoformat(), []).append(h)
    return {d: {"min_app_temp": min(h["app_temp"] for h in g), "min_temp": min(h["temp"] for h in g),
                "max_wind": max(h["wind"] for h in g),
                "min_visibility": min((h["visibility"] for h in g if h["visibility"] is not None), default=None),
                "precip": round(sum(h["precip"] for h in g), 2)}
            for d, g in groups.items() if len(g) >= MIN_NIGHT_HOURS}


def nearest_point(lat, lon):
    return min(POINTS, key=lambda k: (POINTS[k][0] - lat) ** 2 + (POINTS[k][1] - lon) ** 2)


def summarise_next_hours(hours, now_iso, n=6):
    nxt = [h for h in hours if h["ts"] >= now_iso[:13]][:n] or hours[-n:]
    return {"min_app_temp_6h": min(h["app_temp"] for h in nxt),
            "wind": max(h["wind"] for h in nxt),
            "fog": min((h["visibility"] if h["visibility"] is not None else 99999) for h in nxt) < 500}
