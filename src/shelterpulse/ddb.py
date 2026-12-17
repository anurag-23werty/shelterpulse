"""Tiny DynamoDB helpers. Floats must be Decimals in DynamoDB."""
import json
from decimal import Decimal
import boto3
from .config import TABLES

_ddb = boto3.resource("dynamodb")

def table(name):
    return _ddb.Table(TABLES[name])

def to_ddb(obj):
    return json.loads(json.dumps(obj), parse_float=Decimal)

def from_ddb(obj):
    if isinstance(obj, list):
        return [from_ddb(x) for x in obj]
    if isinstance(obj, dict):
        return {k: from_ddb(v) for k, v in obj.items()}
    if isinstance(obj, Decimal):
        return int(obj) if obj == int(obj) else float(obj)
    return obj

def scan_all(name, **kw):
    t, items, start = table(name), [], None
    while True:
        if start:
            kw["ExclusiveStartKey"] = start
        resp = t.scan(**kw)
        items += resp.get("Items", [])
        start = resp.get("LastEvaluatedKey")
        if not start:
            return from_ddb(items)
