"""Team -> report -> shelter assignment (Hungarian algorithm).  OWNER: M3"""
import numpy as np
from scipy.optimize import linear_sum_assignment
from .travel import travel_min

LAMBDA = 0.6  # minutes of travel one priority point is worth


def loc(x):
    return (x["lat"], x["lon"])


def best_shelter(report, candidates, allowed):
    """candidates: shelters near the report; allowed(report, shelter) -> (bool, reason)."""
    reasons, ok = [], []
    for s in candidates:
        free = s.get("forecast", {}).get("p10", 0) - s.get("pending_placements", 0)
        if free < report.get("group_size", 1):
            reasons.append(f"Shelter {s['shelter_code']} skipped: P10 free beds {free}")
            continue
        good, why = allowed(report, s)
        if not good:
            reasons.append(f"Shelter {s['shelter_code']} skipped: {why}")
            continue
        ok.append(s)
    if not ok:
        return None, reasons
    best = min(ok, key=lambda s: travel_min(loc(report), loc(s)))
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
