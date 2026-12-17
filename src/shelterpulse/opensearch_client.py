"""OpenSearch geo search over shelters.  OWNER: M3
Local dev: run OpenSearch in Docker and set OPENSEARCH_ENDPOINT=http://localhost:9200.
Cloud: managed domain on t3.small.search (NOT OpenSearch Serverless - too expensive).
Falls back to an in-memory distance filter when no endpoint is configured.
"""
import json
import requests
from .config import OPENSEARCH_ENDPOINT
from .travel import km

INDEX = "shelters"
MAPPING = {"mappings": {"properties": {
    "shelter_code": {"type": "keyword"}, "purpose": {"type": "keyword"},
    "location": {"type": "geo_point"}, "free_p10": {"type": "integer"},
    "free_p50": {"type": "integer"}, "stale_hours": {"type": "float"}}}}


def _post(path, body):
    # TODO(M3): sign requests with SigV4 for the managed domain (requests-aws4auth) or use
    # fine-grained access control with a master user.
    r = requests.post(f"{OPENSEARCH_ENDPOINT}/{path}", data=json.dumps(body),
                      headers={"Content-Type": "application/json"}, timeout=10)
    r.raise_for_status()
    return r.json()


def index_shelters(shelters):
    if not OPENSEARCH_ENDPOINT:
        return 0
    lines = []
    for s in shelters:
        if s.get("lat") is None:
            continue
        lines.append(json.dumps({"index": {"_index": INDEX, "_id": s["shelter_code"]}}))
        lines.append(json.dumps({"shelter_code": s["shelter_code"], "purpose": s.get("purpose"),
                                 "location": {"lat": s["lat"], "lon": s["lon"]},
                                 "free_p10": s.get("forecast", {}).get("p10", 0),
                                 "free_p50": s.get("forecast", {}).get("p50", 0),
                                 "stale_hours": s.get("stale_hours", 0)}))
    body = "\n".join(lines) + "\n"
    r = requests.post(f"{OPENSEARCH_ENDPOINT}/_bulk", data=body,
                      headers={"Content-Type": "application/x-ndjson"}, timeout=30)
    r.raise_for_status()
    return len(lines) // 2


def shelters_near(lat, lon, all_shelters, radius_km=8, size=15):
    if not OPENSEARCH_ENDPOINT:
        near = [s for s in all_shelters if s.get("lat") is not None and km((lat, lon), (s["lat"], s["lon"])) <= radius_km]
        return sorted(near, key=lambda s: km((lat, lon), (s["lat"], s["lon"])))[:size]
    q = {"size": size,
         "query": {"bool": {"filter": [{"geo_distance": {"distance": f"{radius_km}km",
                                                          "location": {"lat": lat, "lon": lon}}}]}},
         "sort": [{"_geo_distance": {"location": {"lat": lat, "lon": lon}, "order": "asc", "unit": "km"}}]}
    codes = [h["_source"]["shelter_code"] for h in _post(f"{INDEX}/_search", q)["hits"]["hits"]]
    by_code = {s["shelter_code"]: s for s in all_shelters}
    return [by_code[c] for c in codes if c in by_code]
