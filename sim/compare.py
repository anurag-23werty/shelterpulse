"""Compare dispatch policies over many simulated nights.  OWNER: M2
TODO(M2): implement minute-by-minute simulation. Skeleton below shows structure and metrics.
"""
import argparse
import json
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from sim.simulate_night import make_reports, cold_wave_profile  # noqa: E402

POLICIES = ["fcfs", "nearest", "shelterpulse"]


def run_night(seed, policy, teams):
    """TODO(M2): step 1 minute at a time; reports arrive (rate up as temp falls); dispatch with `policy`;
    teams travel (shelterpulse.travel), pickup+dropoff ~10 min; shelters have TRUE free beds from history
    so naive policies can hit a full shelter. Return metrics dict."""
    _ = (make_reports(25, seed), cold_wave_profile())
    return {"hp_wait_min": 0.0, "hp_over_30_pct": 0.0, "wrong_shelter_trips": 0, "placed": 0}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--nights", type=int, default=50)
    p.add_argument("--teams", type=int, default=4)
    p.add_argument("--out", default="sim/results.json")
    a = p.parse_args()
    agg = {}
    for pol in POLICIES:
        runs = [run_night(s, pol, a.teams) for s in range(a.nights)]
        agg[pol] = {k: round(sum(r[k] for r in runs) / len(runs), 2) for k in runs[0]}
    res = {"nights": a.nights, "teams": a.teams, "policies": agg}
    pathlib.Path(a.out).write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))
