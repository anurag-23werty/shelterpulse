"""Deterministic eligibility, ranking and resource alerts."""
from datetime import datetime, timezone
from math import asin, cos, radians, sin, sqrt

WEIGHTS = {"distance": 0.30, "capacity": 0.30, "facilities": 0.25, "freshness": 0.15}
FACILITIES = ("medicalAid", "wheelchairAccessible", "drinkingWater", "sanitation")


def available(shelter):
    return max(0, int(shelter["totalCapacity"]) - int(shelter["occupied"]))


def distance_km(a, b, c, d):
    lat1, lon1, lat2, lon2 = map(radians, (a, b, c, d))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * asin(min(1, sqrt(h)))


def age_hours(shelter, current=None):
    current = current or datetime.now(timezone.utc)
    try:
        updated = datetime.fromisoformat(shelter["lastUpdated"].replace("Z", "+00:00"))
        return max(0, (current - updated).total_seconds() / 3600)
    except (KeyError, TypeError, ValueError):
        return float("inf")


def eligibility(shelter, request):
    reasons = []
    if shelter.get("status") != "OPEN":
        reasons.append("Shelter is not open")
    if available(shelter) < request["familySize"]:
        reasons.append("Insufficient available spaces")
    for key in request.get("requiredFacilities", []):
        if not shelter.get("facilities", {}).get(key, False):
            reasons.append(f"Missing {key}")
    return reasons


def recommend(shelters, request, current=None):
    output = []
    for shelter in shelters:
        if eligibility(shelter, request):
            continue
        distance = distance_km(request["latitude"], request["longitude"], shelter["latitude"], shelter["longitude"])
        age = age_hours(shelter, current)
        parts = {
            "distance": max(0, 1 - distance / 25),
            "capacity": min(1, available(shelter) / max(20, request["familySize"] * 5)),
            "facilities": sum(bool(shelter.get("facilities", {}).get(k)) for k in FACILITIES) / len(FACILITIES),
            "freshness": max(0, 1 - age / 24),
        }
        score = round(100 * sum(WEIGHTS[k] * parts[k] for k in WEIGHTS), 1)
        output.append({"shelter": public_shelter(shelter, current), "distanceKm": round(distance, 1),
                       "score": score, "scoreBreakdown": {k: round(100 * v, 1) for k, v in parts.items()},
                       "reasons": [f"{available(shelter)} spaces available", f"{distance:.1f} km straight-line distance"]})
    return sorted(output, key=lambda x: (-x["score"], x["distanceKm"], x["shelter"]["shelterId"]))


def public_shelter(shelter, current=None):
    item = {k: v for k, v in shelter.items() if k != "operatorSub"}
    item["availableCapacity"] = available(shelter)
    item["ageHours"] = round(age_hours(shelter, current), 1)
    item["stale"] = item["ageHours"] > 6
    return item


def alerts(shelters):
    output = []
    for s in shelters:
        people = max(1, int(s["occupied"]))
        thresholds = {"waterLitres": people * 2, "foodServings": people, "blankets": people}
        for resource, threshold in thresholds.items():
            quantity = int(s.get("resources", {}).get(resource, 0))
            if quantity < threshold:
                output.append({"shelterId": s["shelterId"], "shelterName": s["name"], "resource": resource,
                               "current": quantity, "threshold": threshold, "deficit": threshold - quantity,
                               "severity": "CRITICAL" if quantity < threshold / 2 else "WARNING"})
    return sorted(output, key=lambda a: (a["severity"] != "CRITICAL", -a["deficit"]))
