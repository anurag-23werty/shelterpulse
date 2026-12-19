"""Seed a demo night: 4 teams + synthetic reports into DynamoDB.  OWNER: M1
Usage: python scripts/seed_demo.py --reports 20
"""
import argparse
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from shelterpulse.ddb import table, to_ddb  # noqa: E402
from shelterpulse.new_report import MAX_GROUP  # noqa: E402
from sim.simulate_night import make_reports  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--reports", type=int, default=20)
p.add_argument("--seed", type=int, default=7)
a = p.parse_args()
TEAMS = [("team_1", 28.66, 77.23), ("team_2", 28.59, 77.25), ("team_3", 28.63, 77.21), ("team_4", 28.70, 77.15)]
for tid, lat, lon in TEAMS:
    table("teams").put_item(Item=to_ddb({"team_id": tid, "lat": lat, "lon": lon, "status": "free", "seats": 4}))
for r in make_reports(a.reports, seed=a.seed):
    r["status"] = "open"
    r["group_size"] = min(r["group_size"], MAX_GROUP)  # same limit as the New rescue call form
    table("reports").put_item(Item=to_ddb(r))
print("seeded", len(TEAMS), "teams and", a.reports, "reports")
