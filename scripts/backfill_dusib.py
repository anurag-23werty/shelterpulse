"""One-time backfill: main report + every shelter detail page.  OWNER: M1
Outputs: data/demo_snapshot.html, data/shelters.csv, data/history.csv, data/history_30d_pct.csv
Polite: 1 request/second, honest User-Agent.
"""
import csv
import pathlib
import sys
import time
import requests
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from shelterpulse import dusib  # noqa: E402
from shelterpulse.config import DUSIB_REPORT_URL, DUSIB_DETAIL_URL, USER_AGENT  # noqa: E402

DATA = pathlib.Path(__file__).resolve().parents[1] / "data"
DATA.mkdir(exist_ok=True)
(DATA / "raw").mkdir(exist_ok=True)
H = {"User-Agent": USER_AGENT}

html = requests.get(DUSIB_REPORT_URL, headers=H, timeout=60).text
(DATA / "demo_snapshot.html").write_text(html)
rows = dusib.parse_report(html)
print(f"parsed {len(rows)} shelters from main report")

with open(DATA / "history.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["shelter_code", "date", "day_occ", "night_occ", "capacity"])
    for r in rows:
        for h in r["history"]:
            w.writerow([r["shelter_code"], h["date"], h["day_occ"], h["night_occ"], r["capacity"]])

details = []
for i, r in enumerate(rows):
    page = requests.get(DUSIB_DETAIL_URL.format(nsid=r["nsid"]), headers=H, timeout=60).text
    (DATA / "raw" / f"ns_{r['nsid']}.html").write_text(page)
    d = dusib.parse_detail(page)
    details.append({"shelter_code": r["shelter_code"], "nsid": r["nsid"], "name": r["name"],
                    "section": r["section"], "capacity": r["capacity"], "purpose": d.get("purpose"),
                    "status": d.get("status"), "type": d.get("type"), "group": d.get("group"),
                    "lat": d.get("lat"), "lon": d.get("lon"),
                    "history_30d_pct": "|".join(str(x) for x in d.get("history_30d_pct", []))})
    print(f"[{i + 1}/{len(rows)}] {r['shelter_code']} purpose={d.get('purpose')} latlon={d.get('lat')},{d.get('lon')}")
    time.sleep(1.0)

with open(DATA / "shelters.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(details[0].keys()))
    w.writeheader()
    w.writerows(details)
print("done -> data/shelters.csv, data/history.csv")
