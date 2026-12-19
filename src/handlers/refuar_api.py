"""REFUAR HTTP API. JWT verification is performed by API Gateway for private routes."""
import base64
import gzip
import json
import logging
import os
import time
from decimal import Decimal

import boto3
from botocore.exceptions import ClientError

from staff_identity import principal

from refuar import night_shelters
from refuar.core import FACILITIES, alerts, public_shelter, recommend

log = logging.getLogger(__name__)
log.setLevel(logging.INFO)


def response(code, body):
    return {"statusCode": code, "headers": {"Content-Type": "application/json"}, "body": json.dumps(body, default=str)}


def compressed(event, result):
    """The shelter list is about 90 KB and phones may be on slow networks. API Gateway does not compress for us."""
    accepts = next((v for k, v in (event.get("headers") or {}).items() if k.lower() == "accept-encoding"), "")
    if "gzip" not in accepts:
        return result
    return {**result, "headers": {**result["headers"], "Content-Encoding": "gzip", "Vary": "Accept-Encoding"},
            "body": base64.b64encode(gzip.compress(result["body"].encode(), 6)).decode(), "isBase64Encoded": True}


def normal(value):
    if isinstance(value, Decimal):
        return int(value) if value == int(value) else float(value)
    if isinstance(value, list):
        return [normal(v) for v in value]
    if isinstance(value, dict):
        return {k: normal(v) for k, v in value.items()}
    return value


def table():
    return boto3.resource("dynamodb").Table(os.environ["SHELTERS_TABLE"])


def all_shelters():
    items, start = [], None
    while True:
        kw = {"ExclusiveStartKey": start} if start else {}
        result = table().scan(**kw)
        items.extend(normal(result.get("Items", [])))
        start = result.get("LastEvaluatedKey")
        if not start:
            return items


_night = {"at": 0.0, "items": []}


def all_night_shelters():
    """The rescue stack's real Delhi shelters, read only. Kept for a minute: the data changes every 30."""
    if _night["items"] and time.monotonic() - _night["at"] < 60:
        return _night["items"]
    source = boto3.resource("dynamodb").Table(os.environ["NIGHT_SHELTERS_TABLE"])
    names = {f"#{f}": f for f in night_shelters.FIELDS}
    kw, items = {"ProjectionExpression": ", ".join(names), "ExpressionAttributeNames": names}, []
    while True:
        result = source.scan(**kw)
        items.extend(normal(result.get("Items", [])))
        if not result.get("LastEvaluatedKey"):
            break
        kw["ExclusiveStartKey"] = result["LastEvaluatedKey"]
    _night.update(at=time.monotonic(), items=items)
    return items


def get_shelter(shelter_id):
    return normal(table().get_item(Key={"shelterId": shelter_id}, ConsistentRead=True).get("Item"))


def validate_request(body):
    size = body.get("familySize")
    lat, lon = body.get("latitude"), body.get("longitude")
    needed = body.get("requiredFacilities", [])
    if type(size) is not int or not 1 <= size <= 50:
        raise ValueError("familySize must be an integer from 1 to 50")
    if type(lat) not in (float, int) or type(lon) not in (float, int) or not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ValueError("Valid latitude and longitude are required")
    if not isinstance(needed, list) or any(k not in FACILITIES for k in needed):
        raise ValueError("requiredFacilities contains an unknown facility")


def update(event, shelter_id, body, resources_only=False):
    claims, groups = principal(event)
    if not claims:
        return response(401, {"error": "Authentication required"})
    if "operator" not in groups:
        return response(403, {"error": "Operator access required"})
    sub = claims["sub"]
    shelter = get_shelter(shelter_id)
    if not shelter:
        return response(404, {"error": "Shelter not found"})
    if shelter.get("operatorSub") != sub:
        return response(403, {"error": "Not assigned to this shelter"})
    version = body.get("version")
    if type(version) is not int or version != shelter.get("version", 0):
        return response(409, {"error": "Shelter changed; refresh and retry"})
    allowed = {"resources"} if resources_only else {"occupied", "status"}
    if set(body) - allowed - {"version"} or not (set(body) & allowed):
        raise ValueError("Unsupported update fields")
    if "occupied" in body and (type(body["occupied"]) is not int or not 0 <= body["occupied"] <= shelter["totalCapacity"]):
        raise ValueError("occupied must be within capacity")
    if "status" in body and body["status"] not in ("OPEN", "FULL", "CLOSED"):
        raise ValueError("status must be OPEN, FULL or CLOSED")
    if "resources" in body:
        r = body["resources"]
        if not isinstance(r, dict) or set(r) != {"foodServings", "waterLitres", "blankets"} or any(type(v) is not int or v < 0 for v in r.values()):
            raise ValueError("resources must contain nonnegative integer quantities")
    from datetime import datetime, timezone
    stamp = datetime.now(timezone.utc).isoformat()
    names = {"#v": "version", "#u": "lastUpdated", "#owner": "operatorSub"}
    values = {":old": version, ":new": version + 1, ":stamp": stamp, ":owner": sub}
    updates = ["#v = :new", "#u = :stamp"]
    for field in allowed & set(body):
        names[f"#{field}"] = field
        values[f":{field}"] = body[field]
        updates.append(f"#{field} = :{field}")
    try:
        result = table().update_item(Key={"shelterId": shelter_id}, UpdateExpression="SET " + ", ".join(updates),
                                     ConditionExpression="#v = :old AND #owner = :owner", ExpressionAttributeNames=names,
                                     ExpressionAttributeValues=json.loads(json.dumps(values), parse_float=Decimal), ReturnValues="ALL_NEW")
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return response(409, {"error": "Shelter changed; refresh and retry"})
        raise
    return response(200, public_shelter(normal(result["Attributes"])))


def summary(shelters):
    issues = alerts(shelters)
    structured = {"generatedBy": "rules", "alerts": issues, "text": f"{len(issues)} resource shortages across {len({a['shelterId'] for a in issues})} shelters."}
    model = os.getenv("BEDROCK_MODEL_ID", "")
    if not model or not issues:
        return structured
    try:
        prompt = "Summarize these verified shelter shortages in under 120 words. Only state facts in the JSON. Do not invent capacity, routes or supplies.\n" + json.dumps(issues)
        result = boto3.client("bedrock-runtime").converse(modelId=model, messages=[{"role": "user", "content": [{"text": prompt}]}], inferenceConfig={"maxTokens": 200, "temperature": 0})
        structured["text"] = " ".join(x.get("text", "") for x in result["output"]["message"]["content"])
        structured["generatedBy"] = "bedrock"
    except Exception:
        log.exception("Bedrock summary failed; using rules summary")
    return structured


def handler(event, context):
    method = event.get("requestContext", {}).get("http", {}).get("method", "GET")
    path = event.get("rawPath", "/").rstrip("/") or "/"
    try:
        body = json.loads(event.get("body") or "{}")
        if not isinstance(body, dict):
            raise ValueError("JSON object required")
        parts = path.strip("/").split("/")
        if method == "GET" and path == "/shelters":
            return response(200, [public_shelter(s) for s in all_shelters()])
        if method == "GET" and len(parts) == 2 and parts[0] == "shelters":
            s = get_shelter(parts[1])
            return response(200, public_shelter(s)) if s else response(404, {"error": "Shelter not found"})
        if method == "GET" and path == "/night-shelters":
            wanted = night_shelters.parse(event.get("queryStringParameters"))
            return compressed(event, response(200, night_shelters.search(all_night_shelters(), *wanted)))
        if method == "POST" and path == "/recommend":
            validate_request(body)
            return response(200, {"recommendations": recommend(all_shelters(), body)})
        claims, groups = principal(event)
        if not claims:
            return response(401, {"error": "Authentication required"})
        if method == "GET" and path == "/night-overview":
            if not groups.intersection({"ngo", "ngo_viewer", "coordinator"}):
                return response(403, {"error": "NGO access required"})
            return compressed(event, response(200, night_shelters.overview(all_night_shelters())))
        if method == "GET" and path == "/me/shelters":
            if "operator" not in groups:
                return response(403, {"error": "Operator access required"})
            return response(200, [public_shelter(s) for s in all_shelters() if s.get("operatorSub") == claims["sub"]])
        if method == "PATCH" and len(parts) == 2 and parts[0] == "shelters":
            return update(event, parts[1], body)
        if method == "PATCH" and len(parts) == 3 and parts[0] == "shelters" and parts[2] == "resources":
            return update(event, parts[1], body, True)
        if not groups.intersection({"ngo", "ngo_viewer"}):
            return response(403, {"error": "NGO access required"})
        shelters = all_shelters()
        if method == "GET" and path == "/alerts":
            return response(200, alerts(shelters))
        if method == "GET" and path == "/analytics":
            return response(200, {"shelters": len(shelters), "open": sum(s["status"] == "OPEN" for s in shelters),
                                  "availableSpaces": sum(max(0, s["totalCapacity"] - s["occupied"]) for s in shelters if s["status"] == "OPEN"),
                                  "alerts": len(alerts(shelters))})
        if method == "POST" and path == "/summary":
            return response(200, summary(shelters))
        return response(404, {"error": "Route not found"})
    except (ValueError, TypeError) as exc:
        return response(400, {"error": str(exc)})
    except Exception:
        log.exception("REFUAR API failure")
        return response(500, {"error": "Internal error", "requestId": getattr(context, "aws_request_id", None)})
