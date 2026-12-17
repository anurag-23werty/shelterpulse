"""Geocode shelters without lat/lon using OSM Nominatim (1 req/s).  OWNER: M1
Then hand-fix the largest shelters on a map.
"""
import csv
import pathlib
import time
import requests

DATA = pathlib.Path(__file__).resolve().parents[1] / "data"
rows = list(csv.DictReader(open(DATA / "shelters.csv")))
for r in rows:
    if r.get("lat"):
        continue
    q = f"{r['name']}, Delhi, India"
    res = requests.get("https://nominatim.openstreetmap.org/search", params={"q": q, "format": "json", "limit": 1},
                       headers={"User-Agent": "ShelterPulse-hackathon/0.1"}, timeout=30).json()
    if res:
        r["lat"], r["lon"] = res[0]["lat"], res[0]["lon"]
        r["geocode"] = "nominatim"
    else:
        r["geocode"] = "MISSING"
    print(r["shelter_code"], r.get("lat"), r.get("lon"))
    time.sleep(1.1)
fields = list(rows[0].keys()) + (["geocode"] if "geocode" not in rows[0] else [])
with open(DATA / "shelters_geocoded.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
