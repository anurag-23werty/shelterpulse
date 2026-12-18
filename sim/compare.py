"""Compare dispatch policies by replaying real cold nights in Delhi.  OWNER: M2

See sim/simulate_night.py for exactly which inputs are real, published or assumed. Shelters, purposes and occupancy are
real: each replayed night uses one of the model's held-out December nights, with forecasts made without seeing it.

Every policy gets the same calls, teams, eligibility rules (the production Cedar policy) and 8 km search:
  own_area      how DUSIB works today: each team answers only calls in its own area, oldest first
  fcfs          city-wide: oldest call first, nearest free team
  nearest       city-wide: newest call first, nearest free team
  shelterpulse  production scoring + optimiser.plan on forecast free beds (P10, else P50)
The first three trust the last reported occupancy.
High priority = critical, or score >= 70 once waiting 30 min: fixed per call, so it does not depend on the policy.
People never reached count as waiting until 04:00, so no policy gains by ignoring them.
"""
import argparse
import concurrent.futures as cf
import csv
import functools
import itertools
import json
import math
import pathlib
import random
import sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
from shelterpulse import authz, forecast_model, optimiser, scoring  # noqa: E402
from shelterpulse.travel import km, travel_min  # noqa: E402
from sim.simulate_night import SHIFT_MIN, inputs, make_night  # noqa: E402

POLICIES = ["own_area", "fcfs", "nearest", "shelterpulse"]
ABLATION = "shelterpulse_no_forecast"   # same scoring + optimiser, but trusts the last reported occupancy
P10_ONLY = "shelterpulse_p10_only"      # the earlier rule: never use a shelter without a P10 bed
VARIANTS = [ABLATION, P10_ONLY]
HANDLING_MIN = 10          # pickup + drop-off, split evenly
RADIUS_KM, NEAR = 8, 15    # as in opensearch_client.shelters_near
COORDINATOR = {"sub": "sim", "role": "coordinator", "team": ""}


@functools.lru_cache(maxsize=None)
def _eligible(purpose, age, gender, size, family):
    return authz.can_assign(COORDINATOR, {"age_group": age, "gender": gender, "group_size": size, "is_family": family},
                            {"shelter_code": "x", "purpose": purpose})[0]


def eligible(r, s):
    # "other" = drug treatment / disability units: not open to general intake
    return s["purpose"] != "other" and _eligible(s["purpose"], r["age_group"], r["gender"], r["group_size"], r["is_family"])


@functools.lru_cache(maxsize=None)
def load_nights():
    static = {r["shelter_code"]: r for r in csv.DictReader(open(ROOT / "data/shelters.csv")) if r["lat"]}
    nights = {}
    for h in csv.DictReader(open(ROOT / "data/holdout.csv")):
        s = static.get(h["shelter_code"])
        if not s:
            continue
        cap = int(float(h["capacity"]))
        nights.setdefault(h["date"], []).append({
            "shelter_code": h["shelter_code"], "lat": float(s["lat"]), "lon": float(s["lon"]), "purpose": s["purpose"],
            "true_free": max(0, cap - int(h["night_occ"])), "reported_free": max(0, cap - int(float(h["last_known"]))),
            "forecast": forecast_model.free_beds(cap, [float(h[q]) for q in ("p10", "p50", "p90")])})
    return [nights[d] for d in sorted(nights)]


def weather_at(profile, t):
    return {"min_app_temp_6h": min(profile[int(t // 60):][:6]), "wind": 0, "fog": False}


def drive_min(a, b):
    return travel_min((a["lat"], a["lon"]), (b["lat"], b["lon"]))


def run_night(seed, policy, n_teams, load=1.0):
    data = load_nights()
    reports, night = make_night(seed, load)
    profile = night["temps"]
    shelters = [{**s, "pending_placements": 0, "known_full": False} for s in data[seed % len(data)]]
    by_code = {s["shelter_code"]: s for s in shelters}
    placed_at = dict.fromkeys(by_code, 0)
    # fewer teams than areas: drop some at random, the same ones for every policy
    on_duty = random.Random(seed).sample(inputs()["teams"], n_teams)
    teams = [{**t, "free_at": 0.0} for t in on_duty]
    for r in reports:
        wx = weather_at(profile, r["t"])
        ref = scoring.score(r, wx, 30)
        r["hp"] = ref["critical"] or ref["score"] >= 70
        near = sorted((km((r["lat"], r["lon"]), (s["lat"], s["lon"])), s["shelter_code"]) for s in shelters)
        r["in_range"] = [by_code[c] for d, c in near if d <= RADIUS_KM]
        r["area_team"] = min(on_duty, key=lambda t: drive_min(t, r))["team_id"]
    ours = policy in ("shelterpulse", *VARIANTS)
    if policy == ABLATION:
        for s in shelters:
            s["forecast"] = dict.fromkeys(("p10", "p50", "p90"), s["reported_free"])
    wrong = placed = no_bed = 0
    drive = 0.0

    def believed_free(s):
        if s["known_full"]:
            return 0
        return (s["forecast"]["p10"] if ours else s["reported_free"]) - s["pending_placements"]

    def p50_free(s):
        return 0 if s["known_full"] else s["forecast"]["p50"] - s["pending_placements"]

    def near(r):
        """As in production: the nearest shelters that, as far as this policy knows, have a bed."""
        free_of = p50_free if ours else believed_free
        return list(itertools.islice((s for s in r["in_range"] if free_of(s) >= 1), NEAR))

    def pick_shelter(r, tried=()):
        options = near(r)
        for free_of in (believed_free, p50_free) if ours and policy != P10_ONLY else (believed_free,):
            for s in options:
                if s["shelter_code"] not in tried and eligible(r, s) and free_of(s) >= r["group_size"]:
                    return s
        return None

    def candidates(r):
        """Shelters offered to the optimiser. Hiding P50 turns its fallback off."""
        if policy != P10_ONLY:
            return near(r)
        return [{**s, "forecast": {**s["forecast"], "p50": s["forecast"]["p10"]}} for s in near(r)]

    def dispatch(team, r, s, now):
        """Play the whole trip forward; the team is busy until it ends."""
        nonlocal wrong, placed, no_bed, drive
        leg = drive_min(team, r)
        t, drive = now + leg, drive + leg
        r["reached"] = t
        if r["outcome"] != "placed":        # refused help, or nobody there: the team is free again on the spot
            team.update(lat=r["lat"], lon=r["lon"], free_at=t + HANDLING_MIN / 2)
            return
        t, at, tried = t + HANDLING_MIN / 2, r, []
        while s:
            leg = drive_min(at, s)
            t, drive = t + leg, drive + leg
            at, code = s, s["shelter_code"]
            tried.append(code)
            if s["true_free"] - placed_at[code] >= r["group_size"]:
                placed_at[code] += r["group_size"]
                s["pending_placements"] += r["group_size"]
                placed += r["group_size"]
                break
            wrong += 1
            s["known_full"] = True
            s = pick_shelter(r, tried)
        else:
            no_bed += 1
        team.update(lat=at["lat"], lon=at["lon"], free_at=t + HANDLING_MIN / 2)

    waiting, nxt = [], 0
    for now in range(SHIFT_MIN):
        while nxt < len(reports) and reports[nxt]["t"] <= now:
            waiting.append(reports[nxt])
            nxt += 1
        free = [t for t in teams if t["free_at"] <= now]
        if not free or not waiting:
            continue
        if ours:
            for r in waiting:
                r["score"] = scoring.score(r, weather_at(profile, now), now - r["t"])["score"]
            for s in shelters:   # what the optimiser may use: forecast, or zero once found full
                if s["known_full"]:
                    s["forecast"] = {"p10": 0, "p50": 0, "p90": 0}
            items = optimiser.plan(waiting, free, candidates, lambda r, s: (eligible(r, s), ""))
            jobs = [(i["team"], i["report"], i["shelter"]) for i in items if i["team"]]
            lookup = {r["report_id"]: r for r in waiting}
            for tid, rid, code in jobs:
                r = lookup[rid]
                dispatch(next(t for t in free if t["team_id"] == tid), r, by_code[code], now)
                waiting.remove(r)
        else:
            for r in sorted(waiting, key=lambda r: r["t"], reverse=policy == "nearest"):
                if not free:
                    break
                s = pick_shelter(r)
                if s:
                    allowed = [t for t in free if policy != "own_area" or t["team_id"] == r["area_team"]]
                    if not allowed:
                        continue
                    team = min(allowed, key=lambda t: drive_min(t, r))
                    dispatch(team, r, s, now)
                    free.remove(team)
                    waiting.remove(r)

    def waits(rs):
        return [min(r.get("reached", SHIFT_MIN), SHIFT_MIN) - r["t"] for r in rs]
    hp, every = waits([r for r in reports if r["hp"]]), waits(reports)
    low = waits([r for r in reports if not r["hp"]])
    mean = lambda v: sum(v) / len(v) if v else 0.0   # noqa: E731
    return {"hp_wait_min": mean(hp), "hp_over_30_pct": 100 * mean([w > 30 for w in hp]),
            "wrong_shelter_trips": wrong, "placed": placed, "all_wait_min": mean(every), "low_wait_min": mean(low),
            "reached_pct": 100 * mean(["reached" in r and r["reached"] <= SHIFT_MIN for r in reports]),
            "no_bed_found": no_bed, "drive_min_per_call": drive / max(1, sum("reached" in r for r in reports)), "reports": len(reports), "hp_reports": len(hp)}


def _job(args):
    return run_night(*args)


def ci95(diffs, seed=0):
    rnd, n = random.Random(seed), len(diffs)
    m = sorted(sum(rnd.choices(diffs, k=n)) / n for _ in range(2000))
    return [round(m[50], 1), round(m[1949], 1)]


def compare(pool, nights, teams, load=1.0):
    runs = {p: list(pool.map(_job, [(s, p, teams, load) for s in nights], chunksize=2)) for p in POLICIES + VARIANTS}
    means = {p: {k: round(sum(r[k] for r in rs) / len(rs), 2) for k in rs[0]} for p, rs in runs.items()}

    def gain(a, b, k):      # mean nightly difference a - b, with its 95% interval
        d = [x[k] - y[k] for x, y in zip(runs[a], runs[b]) if x["hp_reports"] or not k.startswith("hp")]
        return {"mean": round(sum(d) / len(d), 1), "ci95": ci95(d)}
    return {"nights": len(nights), "teams": teams, "load": load, "variants": {v: means.pop(v) for v in VARIANTS},
            "policies": means,
            "hp_wait_saved_min": {f"{ours} vs {p}": gain(p, ours, "hp_wait_min")
                                  for ours in ("shelterpulse", P10_ONLY) for p in POLICIES[:3]},
            "wrong_trips_saved": {f"{ours} vs {p}": gain(p, ours, "wrong_shelter_trips")
                                  for ours in ("shelterpulse", P10_ONLY) for p in POLICIES[:3]}}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--nights", type=int, default=0, help="use only N nights, spread evenly (default: every cold night)")
    p.add_argument("--teams", type=int, default=0, help="default: every team that has an area this winter")
    p.add_argument("--out", default="sim/results.json")
    a = p.parse_args()
    i = inputs()
    total, teams = len(i["nights"]), a.teams or len(i["teams"])
    nights = list(range(0, total, max(1, total // a.nights)))[:a.nights] if a.nights else list(range(total))
    with cf.ProcessPoolExecutor(max_workers=4) as pool:
        res = compare(pool, nights, teams)
        some = nights[::4]      # every fourth night is enough for the stress cases
        res["sensitivity"] = [{"case": "half the teams", **compare(pool, some, teams // 2)},
                              {"case": "twice the calls", **compare(pool, some, teams, 2.0)},
                              {"case": "half the teams, twice the calls", **compare(pool, some, teams // 2, 2.0)}]
    res["inputs"] = {"refused": round(i["refused"], 3), "not_found": round(i["not_found"], 3),
                     "first_night": i["nights"][0]["date"], "last_night": i["nights"][-1]["date"]}
    res["note"] = ("Replays real cold nights: DUSIB rescue totals, teams, shelters and occupancy, Open-Meteo weather. "
                   "Individual calls are reconstructed; see sim/simulate_night.py.")
    pathlib.Path(a.out).write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=2))
