"""Evaluate the exported quantile model in pure Python.  OWNER: M2

ml/train.py trains with LightGBM and exports model.json. Serving needs only this file (no LightGBM, which
requires libgomp, missing from the Lambda runtime). The SageMaker endpoint runs the same code, so
USE_SAGEMAKER=true and =false give the same numbers.
"""
import json
import math
import pathlib

QUANTILES = ("p10", "p50", "p90")
LOCAL_MODEL = pathlib.Path(__file__).with_name("model.json")


def load(path=LOCAL_MODEL):
    return json.loads(pathlib.Path(path).read_text())


def _leaf(node, x):
    while "v" not in node:
        val = x[node["f"]]
        if val is None or math.isnan(val):
            # LightGBM: features never missing in training treat NaN as 0, others use the learned default side
            left = node["d"] if node["m"] == "NaN" else 0.0 <= node["t"]
        else:
            left = val <= node["t"]
        node = node["l"] if left else node["r"]
    return node["v"]


def scale(feats):
    """Typical size of a night-to-night change; the model predicts changes in these units."""
    return math.sqrt(max(1.0, feats["last_known"]))


def predict(model, feats):
    """(p10, p50, p90) head count for tonight, ordered and never negative."""
    x = [feats[name] for name in model["features"]]
    s, base = scale(feats), feats["last_known"]
    lo, mid, hi = sorted(sum(_leaf(t, x) for t in model["trees"][q]) for q in QUANTILES)
    widen = model["calibration"]["fresh" if feats["nights_since"] <= 1 else "stale"]
    return tuple(max(0.0, base + s * d) for d in (lo - widen, mid, hi + widen))


def free_beds(capacity, occupancy):
    """Occupancy quantiles -> free-bed quantiles. Pessimistic free beds come from HIGH occupancy."""
    o10, o50, o90 = occupancy
    cap = capacity or 0
    return {"p10": max(0, math.floor(cap - o90)), "p50": max(0, math.floor(cap - o50)), "p90": max(0, math.floor(cap - o10))}
