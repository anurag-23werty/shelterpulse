"""SageMaker handlers. Input: JSON list of feature dicts (null = missing). Output: [{p10,p50,p90}] OCCUPANCY.  OWNER: M2"""
import json
import os
from shelterpulse import forecast_model


def model_fn(model_dir):
    return forecast_model.load(os.path.join(model_dir, "model.json"))


def input_fn(body, content_type):
    return json.loads(body)


def predict_fn(rows, model):
    return [dict(zip(forecast_model.QUANTILES, forecast_model.predict(model, r))) for r in rows]


def output_fn(pred, accept):
    return json.dumps(pred)
