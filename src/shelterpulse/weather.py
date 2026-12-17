"""Open-Meteo weather (free, no key).  OWNER: M1"""
import requests

POINTS = {  # TODO(M1): refine to district centres
    "central": (28.650, 77.230), "north": (28.720, 77.200), "north_east": (28.690, 77.290),
    "east": (28.630, 77.290), "shahdara": (28.670, 77.290), "new_delhi": (28.610, 77.210),
    "south": (28.530, 77.220), "south_east": (28.560, 77.270), "south_west": (28.580, 77.060),
    "west": (28.650, 77.100), "north_west": (28.720, 77.100),
}
VARS = "temperature_2m,apparent_temperature,wind_speed_10m,visibility,precipitation"


def forecast(lat, lon, days=2):
    url = ("https://api.open-meteo.com/v1/forecast"
           f"?latitude={lat}&longitude={lon}&hourly={VARS}&forecast_days={days}&timezone=UTC")
    h = requests.get(url, timeout=20).json()["hourly"]
    return [{"ts": t, "temp": a, "app_temp": b, "wind": c, "visibility": d, "precip": e}
            for t, a, b, c, d, e in zip(h["time"], h["temperature_2m"], h["apparent_temperature"],
                                        h["wind_speed_10m"], h["visibility"], h["precipitation"])]


def archive(lat, lon, start, end):
    url = ("https://archive-api.open-meteo.com/v1/archive"
           f"?latitude={lat}&longitude={lon}&start_date={start}&end_date={end}"
           "&hourly=temperature_2m,apparent_temperature,wind_speed_10m,precipitation&timezone=Asia/Kolkata")
    return requests.get(url, timeout=60).json()["hourly"]


def nearest_point(lat, lon):
    return min(POINTS, key=lambda k: (POINTS[k][0] - lat) ** 2 + (POINTS[k][1] - lon) ** 2)


def summarise_next_hours(hours, now_iso, n=6):
    nxt = [h for h in hours if h["ts"] >= now_iso[:13]][:n] or hours[:n]
    return {"min_app_temp_6h": min(h["app_temp"] for h in nxt),
            "wind": max(h["wind"] for h in nxt),
            "fog": min((h["visibility"] or 99999) for h in nxt) < 500}
