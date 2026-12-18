"""Rebuild the rescue calls of a REAL Delhi winter night.  OWNER: M2

DUSIB publishes nightly totals, never individual calls (and should not: they are about vulnerable people). So each
night keeps its real totals and weather, and only the individual calls inside it are generated. What is what:

REAL, from the pipeline
  how many people, which teams, hour-by-hour feels-like temperature    data/rescue_daily.csv (DUSIB + Open-Meteo)
  share of calls refused / nobody found                                DUSIB complaint totals, winters 2018-22
  team areas, 22:00-04:00 shift                                        data/teams.csv, Winter Action Plan 2025-26
  places people sleep out                                              this winter's DUSIB tent sites, which the plan
                                                                       puts at "high concentration of homeless people"
  share of people in families                                          occupancy of DUSIB family shelters
PUBLISHED SURVEYS
  men 87%, women 4.7%                                                  IGSSS 2009, quoted in Mander (HLRN) 2010
  60 or older: 17 of 134 adults; mean family size 5.4                  Mangal et al. 2018, a Delhi family shelter
ASSUMED, no public figure exists
  time of each call (even over the shift), 500 m scatter, unwell 10%, cover 60/30/10, seen before 15%
"""
import csv
import datetime as dt
import functools
import pathlib
import random

DATA = pathlib.Path(__file__).resolve().parents[1] / "data"
SHIFT_MIN = 360                                   # 22:00 -> 04:00
WOMEN = 4.7 / (87 + 4.7)
ELDERLY = 17 / 134
FAMILY_SIZES = (3, 4, 5, 6, 7, 8)                 # mean 5.5
UNWELL, REPEAT, COVER = 0.10, 0.15, (("open", "partial", "enclosed"), (0.6, 0.3, 0.1))
COLD = 8.0                                        # feels-like C; nights this cold are simulated


def _rows(name):
    return list(csv.DictReader(open(DATA / name)))


@functools.lru_cache(maxsize=None)
def inputs():
    """Everything measured, loaded once."""
    shelters = {s["shelter_code"]: s for s in _rows("shelters.csv") if s["lat"]}
    recent = [h for h in _rows("history.csv") if h["shelter_code"] in shelters]
    last = max(h["date"] for h in recent)
    week = (dt.date.fromisoformat(last) - dt.timedelta(days=6)).isoformat()
    active = {h["shelter_code"] for h in recent if h["date"] >= week}
    sites = [(float(s["lat"]), float(s["lon"]), int(s["capacity"] or 0)) for c, s in shelters.items()
             if c in active and s["section"] not in ("RCC BUILDING", "PORTA CABIN")]
    tonight = [(shelters[h["shelter_code"]]["purpose"], int(h["night_occ"])) for h in recent if h["date"] == last]
    in_families = sum(n for p, n in tonight if p == "family") / sum(n for _, n in tonight)

    rescue = _rows("rescue_daily.csv")
    num = lambda r, k: float(r[k] or 0)   # noqa: E731
    calls = [r for r in rescue if r["season"] >= "2018-19"]
    attended = sum(num(r, "complaints_attended") for r in calls)
    nights = [{"date": r["date"], "people": num(r, "teams_shifted") + num(r, "complaints_rescued"), "teams": int(float(r["teams"])),
               "temps": [float(t) for t in r["hourly_app_temp"].split("|")]}
              for r in rescue if r["nights_covered"] == "1" and r["hourly_app_temp"] and num(r, "min_app_temp") < COLD]
    size = sum(FAMILY_SIZES) / len(FAMILY_SIZES)
    return {
        "sites": sites, "nights": [n for n in nights if n["people"] > 0 and len(n["temps"]) >= 10],
        "refused": sum(num(r, "complaints_refused") for r in calls) / attended,
        "not_found": sum(num(r, "complaints_not_found") for r in calls) / attended,
        "family_groups": (in_families / size) / (in_families / size + 1 - in_families),
        "teams": [{"team_id": t["team_id"], "lat": float(t["lat"]), "lon": float(t["lon"])} for t in _rows("teams.csv")],
    }


def _group(rnd, i):
    lat, lon, _ = rnd.choices(i["sites"], [s[2] for s in i["sites"]])[0]
    family = rnd.random() < i["family_groups"]
    woman = rnd.random() < (0.5 if family else WOMEN)
    return {
        "lat": lat + rnd.gauss(0, 0.0045), "lon": lon + rnd.gauss(0, 0.005),
        "age_group": "elderly" if rnd.random() < ELDERLY else "adult", "gender": "female" if woman else "male",
        "group_size": rnd.choice(FAMILY_SIZES) if family else 1, "is_family": family, "with_child": family,
        "injured_or_unwell": rnd.random() < UNWELL, "cover_type": rnd.choices(*COVER)[0],
        "repeat_sighting": rnd.random() < REPEAT, "synthetic": True}


def make_reports(n, seed=0, start=None):
    """n reports from the last 90 minutes, for seeding the demo."""
    rnd, i = random.Random(seed), inputs()
    start = start or dt.datetime.now(dt.timezone.utc)
    return [{"report_id": f"sim_{seed}_{k}", **_group(rnd, i),
             "created_at": (start - dt.timedelta(minutes=rnd.randint(0, 90))).isoformat()} for k in range(n)]


def make_night(index, load=1.0):
    """Calls of the index-th cold night. The night's real rescue count is scaled to the teams running this winter, and
    raised so that after real-world refusals and empty searches the same number of people is there to be brought in."""
    i = inputs()
    night = i["nights"][index]
    rnd = random.Random(night["date"])
    target = night["people"] * len(i["teams"]) / night["teams"] * load
    out, reachable = [], 0
    while reachable < target:
        g = _group(rnd, i)
        x = rnd.random()
        g["outcome"] = "not_found" if x < i["not_found"] else "refused" if x < i["not_found"] + i["refused"] else "placed"
        reachable += g["group_size"] * (g["outcome"] == "placed")
        out.append({**g, "t": rnd.uniform(0, SHIFT_MIN)})
    out.sort(key=lambda g: g["t"])
    return [{"report_id": f"sim_{night['date']}_{k}", **g} for k, g in enumerate(out)], night
