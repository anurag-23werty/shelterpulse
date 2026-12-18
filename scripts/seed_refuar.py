"""Seed simulated REFUAR shelters. Assign operatorSub before live operator login."""
import json
import os
from pathlib import Path

import boto3

table = boto3.resource("dynamodb").Table(os.environ["SHELTERS_TABLE"])
items = json.loads((Path(__file__).resolve().parents[1] / "data" / "refuar-shelters.json").read_text())
with table.batch_writer() as batch:
    for item in items:
        batch.put_item(Item=json.loads(json.dumps(item), parse_float=__import__("decimal").Decimal))
print(f"Seeded {len(items)} simulated shelters")
