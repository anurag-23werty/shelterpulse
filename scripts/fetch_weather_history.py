"""Daily weather history per Delhi point for ML training.  OWNER: M1 (for M2)"""
import csv
import pathlib
import sys
from collections import defaultdict
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from shelterpulse import weather  # noqa: E402

START, END = "2026-10-01", "2026-12-16"   # TODO(M1): match history dates
out = pathlib.Path(__file__).resolve().parents[1] / "data" / "weather_daily.csv"
with open(out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["date", "point", "min_app_temp", "min_temp", "max_wind", "precip"])
    for name, (lat, lon) in weather.POINTS.items():
        h = weather.archive(lat, lon, START, END)
        day = defaultdict(lambda: {"app": [], "t": [], "w": [], "p": []})
        for ts, t, a, wd, p in zip(h["time"], h["temperature_2m"], h["apparent_temperature"],
                                   h["wind_speed_10m"], h["precipitation"]):
            d = day[ts[:10]]
            d["app"].append(a); d["t"].append(t); d["w"].append(wd); d["p"].append(p or 0)
        for date, d in sorted(day.items()):
            if d["app"] and d["app"][0] is not None:
                w.writerow([date, name, min(d["app"]), min(d["t"]), max(d["w"]), sum(d["p"])])
        print("ok", name)
