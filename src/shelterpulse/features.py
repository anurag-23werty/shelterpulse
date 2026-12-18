"""Forecast features, shared by training (ml/) and serving (forecast_batch).  OWNER: M2

One function builds the vector in both places, so the model never sees different inputs in production.
Pure Python: no pandas, so it runs in Lambda unchanged.
"""
import datetime as dt
import statistics

PURPOSES = ("general", "women", "family", "children", "other")
FEATURES = ["capacity", "last_known", "nights_since", "lag_1", "lag_7", "roll_mean_7", "roll_std_7", "trend_3",
            "rate_last", "min_app_temp", "temp_delta", "dow"] + [f"purpose_{p}" for p in PURPOSES]
LOOKBACK = 7   # the live report only shows 7 nights


def build(capacity, purpose, history, night, min_app_temp, prev_min_app_temp):
    """Feature dict for `night` (date), or None if nothing was reported in the 7 nights before it.

    history: {ISO date: night head count}. Only dates strictly before `night` are read.
    """
    past = [history.get((night - dt.timedelta(days=k)).isoformat()) for k in range(1, LOOKBACK + 1)]
    known = [v for v in past if v is not None]
    if not known:
        return None
    nan = float("nan")
    num = lambda v: nan if v is None else float(v)   # noqa: E731
    f = {
        "capacity": float(capacity or 0), "last_known": float(known[0]),
        "nights_since": float(next(i for i, v in enumerate(past) if v is not None) + 1),
        "lag_1": num(past[0]), "lag_7": num(past[6]),
        "roll_mean_7": statistics.fmean(known), "roll_std_7": statistics.pstdev(known),
        "trend_3": known[0] - statistics.fmean(known[:3]),
        "rate_last": known[0] / max(1, capacity or 0),
        "min_app_temp": num(min_app_temp),
        "temp_delta": nan if min_app_temp is None or prev_min_app_temp is None else min_app_temp - prev_min_app_temp,
        "dow": float(night.weekday()),
    }
    f.update({f"purpose_{p}": float(purpose == p) for p in PURPOSES})
    return f
