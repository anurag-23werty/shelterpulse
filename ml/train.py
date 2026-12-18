"""Quantile LightGBM (P10/P50/P90) for tonight's shelter occupancy. Runs locally or as a SageMaker job.  OWNER: M2

Predicts the change since the last reported night, in units of sqrt(last count).
Evaluation replays production: each test night is forecast by a model fitted only on earlier nights, and P10-P90 is
widened (conformal calibration) using its misses on the previous CALIB nights only, separately for shelters that
reported last night ("fresh") and those that did not ("stale"). Hyperparameters were not tuned on the test nights.
Outputs: model.json (fitted on every night), metrics.json, holdout.csv (out-of-sample forecasts, used by the simulator)
"""
import argparse
import json
import math
import os
import pathlib
import sys
import lightgbm as lgb
import numpy as np
import pandas as pd
ROOT = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT.parent / "src")]   # SageMaker copies shelterpulse/ next to this file
from shelterpulse import forecast_model  # noqa: E402
from shelterpulse.features import FEATURES  # noqa: E402

ALPHAS = {"p10": 0.1, "p50": 0.5, "p90": 0.9}
PARAMS = dict(n_estimators=150, learning_rate=0.04, num_leaves=8, min_child_samples=40, subsample=0.8,
              subsample_freq=1, colsample_bytree=0.8, reg_lambda=5.0, random_state=0, n_jobs=4, verbose=-1)


def _compact(node, names):
    if "leaf_value" in node:
        return {"v": node["leaf_value"]}
    assert node["decision_type"] == "<="
    return {"f": node["split_feature"], "t": node["threshold"], "d": node["default_left"], "m": node["missing_type"],
            "l": _compact(node["left_child"], names), "r": _compact(node["right_child"], names)}


def fit(df):
    y = (df["night_occ"] - df["last_known"]) / np.sqrt(df["last_known"].clip(lower=1))
    trees, boosters = {}, {}
    for q, alpha in ALPHAS.items():
        m = lgb.LGBMRegressor(objective="quantile", alpha=alpha, **PARAMS).fit(df[FEATURES], y)
        boosters[q] = m
        trees[q] = [_compact(t["tree_structure"], FEATURES) for t in m.booster_.dump_model()["tree_info"]]
    return {"features": FEATURES, "calibration": {"fresh": 0.0, "stale": 0.0}, "trees": trees}, boosters


def predict(model, df):
    return np.array([forecast_model.predict(model, r) for r in df[FEATURES].to_dict("records")])


def misses(df, p):
    """How far each actual fell outside the raw P10-P90, in model units (negative = inside)."""
    y = df["night_occ"].to_numpy()
    return np.maximum(p[:, 0] - y, y - p[:, 2]) / np.sqrt(df["last_known"].clip(lower=1)).to_numpy()


def margins(recent, target=0.8):
    """Conformalised quantile regression: widen so P10-P90 would have covered `target` of the recent nights."""
    stale = recent["nights_since"] > 1
    real_stale = stale & (recent["gap"] == 0)
    if real_stale.sum() >= 20:      # shelters that really miss reports are more erratic than our hidden-report copies
        stale = real_stale
    out = {}
    for name, mask in (("fresh", recent["nights_since"] <= 1), ("stale", stale)):
        m = recent.loc[mask, "miss"]
        out[name] = max(0.0, float(np.quantile(m, min(1.0, target * (1 + 1 / len(m)))))) if len(m) else 0.0
    return out


def evaluate(df, p):
    y, base = df["night_occ"].to_numpy(), df["last_known"].to_numpy()
    cold = df["temp_delta"].to_numpy() <= -1.5
    stale = df["nights_since"].to_numpy() > 1
    inside = (y >= p[:, 0]) & (y <= p[:, 2])

    def group(mask):
        return {"n": int(mask.sum()), "mae_model": round(float(np.abs(p[mask, 1] - y[mask]).mean()), 3),
                "mae_baseline": round(float(np.abs(base[mask] - y[mask]).mean()), 3),
                "coverage": round(float(inside[mask].mean()), 3)} if mask.any() else {"n": 0}
    return {"all": group(np.ones(len(y), bool)), "colder_nights": group(cold), "stale_reports": group(stale),
            "changed_nights": group(y != base), "mean_interval_width_beds": round(float((p[:, 2] - p[:, 0]).mean()), 2)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", default=os.environ.get("SM_CHANNEL_TRAIN", "data"))
    ap.add_argument("--model-dir", default=os.environ.get("SM_MODEL_DIR", "model"))
    ap.add_argument("--test-nights", type=int, default=7)
    ap.add_argument("--calib-nights", type=int, default=5)
    a = ap.parse_args()

    df = pd.read_csv(os.path.join(a.train, "train.csv"), dtype={"shelter_code": str})
    nights = sorted(df["date"].unique())
    folds, done = nights[-a.test_nights - a.calib_nights:], []
    for night in folds:
        model, boosters = fit(df[df.date < night])
        te = df[df.date == night].copy()
        te[["p10", "p50", "p90"]] = raw = predict(model, te)
        te["miss"] = misses(te, raw)
        if len(done) >= a.calib_nights:
            model["calibration"] = margins(pd.concat(done[-a.calib_nights:]))
            te[["p10", "p50", "p90"]] = predict(model, te)
        done.append(te)
    # the pure-Python evaluator must reproduce LightGBM exactly
    ours = [sum(forecast_model._leaf(t, [r[f] for f in FEATURES]) for t in model["trees"]["p50"])
            for r in te[FEATURES].to_dict("records")]
    assert np.allclose(boosters["p50"].predict(te[FEATURES]), ours), "exported model disagrees with LightGBM"

    test = pd.concat(done[a.calib_nights:])
    real = test[test.gap == 0]
    cols = ["p10", "p50", "p90"]
    ship, _ = fit(df)
    ship["calibration"] = margins(pd.concat(done[-a.calib_nights:]))
    metrics = {"baseline": "tonight = last reported night", "n_test": len(real), "test_nights": [folds[a.calib_nights], folds[-1]],
               "shelters": int(real.shelter_code.nunique()), "calibration": {k: round(v, 3) for k, v in ship["calibration"].items()},
               **evaluate(real, real[cols].to_numpy()),
               "latest_reports_hidden": {f"{g}_nights": evaluate(x, x[cols].to_numpy())["all"]
                                         for g, x in test[test.gap > 0].groupby("gap")}}
    print(json.dumps(metrics, indent=2))

    out = pathlib.Path(a.model_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    real[["shelter_code", "date", "night_occ", "capacity", "last_known", "nights_since"] + cols].round(2).to_csv(
        out / "holdout.csv", index=False)
    (out / "model.json").write_text(json.dumps(ship, separators=(",", ":")))


if __name__ == "__main__":
    main()
