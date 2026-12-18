"""Team -> report -> shelter assignment (Hungarian algorithm).  OWNER: M3"""
import numpy as np
from scipy.optimize import linear_sum_assignment
from .travel import travel_min

LAMBDA = 0.6  # minutes of travel one priority point is worth


def loc(x):
    return (x["lat"], x["lon"])


def free_beds(shelter, level):
    return (shelter.get("forecast", {}).get(level) or 0) - shelter.get("pending_placements", 0)


def best_shelter(report, candidates, allowed):
    """candidates: shelters near the report; allowed(report, shelter) -> (bool, reason).

    Nearest shelter that very likely has room (P10). Only if there is none, the nearest that probably has room (P50):
    in the simulation, waiting in the cold for a near-certain bed cost more than the extra trips to a full shelter.
    """
    size = report.get("group_size", 1)
    reasons, unsure = [], []

    def nearest(shelters):
        ok = []
        for s in shelters:
            good, why = allowed(report, s)
            if good:
                ok.append(s)
            else:
                reasons.append(f"Shelter {s['shelter_code']} skipped: {why}")
        return min(ok, key=lambda s: travel_min(loc(report), loc(s)), default=None)

    best = nearest([s for s in candidates if free_beds(s, "p10") >= size])
    if best is None:
        unsure = [s for s in candidates if free_beds(s, "p10") < size <= free_beds(s, "p50")]
        best = nearest(unsure)
        if best is not None:
            return best, [f"Shelter {best['shelter_code']}: bed likely, not certain - call ahead"] + reasons
    for s in candidates:
        if free_beds(s, "p10") < size and s not in unsure:
            level = "P10" if best is not None else "P50"
            reasons.append(f"Shelter {s['shelter_code']} skipped: {level} free beds {free_beds(s, level.lower())}")
    return best, reasons


def plan(reports, teams, shelters_near, allowed):
    """Return plan items (see docs/CONTRACTS.md). Unmatched reports get an escalation item."""
    free_teams = [t for t in teams if t.get("status", "free") == "free"]
    cols, escalate = [], []
    for r in sorted(reports, key=lambda x: -x["score"]):
        s, why = best_shelter(r, shelters_near(r), allowed)
        if s is None:
            escalate.append({"report": r["report_id"], "team": None, "shelter": None, "eta_min": None,
                             "reasons": why + ["No suitable bed nearby - escalate to control room"]})
        else:
            cols.append((r, s, why))
    if not free_teams or not cols:
        return escalate
    cost = np.zeros((len(free_teams), len(cols)))
    for i, t in enumerate(free_teams):
        for j, (r, s, _) in enumerate(cols):
            cost[i, j] = travel_min(loc(t), loc(r)) + travel_min(loc(r), loc(s)) - LAMBDA * r["score"]
    ri, ci = linear_sum_assignment(cost)
    out = []
    for i, j in zip(ri, ci):
        t, (r, s, why) = free_teams[i], cols[j]
        fc = s.get("forecast", {})
        out.append({"team": t["team_id"], "report": r["report_id"], "shelter": s["shelter_code"],
                    "eta_min": round(travel_min(loc(t), loc(r))),
                    "reasons": [f"priority {r['score']:.0f}",
                                f"Shelter {s['shelter_code']}: {fc.get('p10')}-{fc.get('p90')} free beds"] + why})
    return out + escalate
