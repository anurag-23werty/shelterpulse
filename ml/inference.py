"""SageMaker inference handlers. Input: JSON list of feature dicts. Output: [{p10,p50,p90}]  OWNER: M2"""
import json
import os
import joblib
import pandas as pd


def model_fn(model_dir):
    return joblib.load(os.path.join(model_dir, "model.joblib"))


def input_fn(body, content_type):
    return pd.DataFrame(json.loads(body))


def predict_fn(df, bundle):
    X = df.reindex(columns=bundle["features"], fill_value=0)
    m = bundle["models"]
    return [{"p10": float(a), "p50": float(b), "p90": float(c)}
            for a, b, c in zip(m[0.1].predict(X), m[0.5].predict(X), m[0.9].predict(X))]


def output_fn(pred, accept):
    return json.dumps(pred)
