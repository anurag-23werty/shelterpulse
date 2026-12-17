"""Quantile LightGBM (P10/P50/P90) on night occupancy. Runs locally or as a SageMaker job.  OWNER: M2"""
import argparse
import json
import os
import joblib
import lightgbm as lgb
import pandas as pd

p = argparse.ArgumentParser()
p.add_argument("--train", default=os.environ.get("SM_CHANNEL_TRAIN", "data"))
p.add_argument("--model-dir", default=os.environ.get("SM_MODEL_DIR", "model"))
p.add_argument("--test-days", type=int, default=3)
a = p.parse_args()

df = pd.read_csv(os.path.join(a.train, "train.csv"), parse_dates=["date"])
cut = df["date"].max() - pd.Timedelta(days=a.test_days)
tr, te = df[df.date <= cut], df[df.date > cut]
X = [c for c in df.columns if c not in ("shelter_code", "date", "night_occ", "day_occ")]

models = {}
for q in (0.1, 0.5, 0.9):
    m = lgb.LGBMRegressor(objective="quantile", alpha=q, n_estimators=400, learning_rate=0.05,
                          num_leaves=15, min_child_samples=10, verbose=-1)
    m.fit(tr[X], tr["night_occ"])
    models[q] = m

pred = {q: models[q].predict(te[X]) for q in models}
mae = float((abs(pred[0.5] - te["night_occ"])).mean())
mae_base = float((abs(te["lag_1"] - te["night_occ"])).mean())
cover = float(((te["night_occ"] >= pred[0.1]) & (te["night_occ"] <= pred[0.9])).mean())
metrics = {"mae_model": mae, "mae_baseline_lag1": mae_base, "p10_p90_coverage": cover,
           "n_train": len(tr), "n_test": len(te)}
print(json.dumps(metrics, indent=2))

os.makedirs(a.model_dir, exist_ok=True)
joblib.dump({"models": models, "features": X}, os.path.join(a.model_dir, "model.joblib"))
json.dump(metrics, open(os.path.join(a.model_dir, "metrics.json"), "w"), indent=2)
