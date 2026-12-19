"""Public search over the real Delhi night shelters (DUSIB reports + our bed forecast).
Read only. Returns chosen fields only, so nothing internal to the rescue side is published.
"""
from datetime import datetime, timezone

from refuar.core import distance_km

OLD_HOURS = 24        # same limit as the rescue screen
MAX_MATCHES = 10
FIELDS = ("shelter_code", "name", "section", "purpose", "capacity", "lat", "lon", "geocode",
          "last_reported_at", "forecast", "pending_placements")
# Who may be sent where. Mirrors policies/shelterpulse.cedar; "other" shelters (e.g. drug rehabilitation) are never suggested.
SUITABLE = {"general": {"general"}, "women": {"women", "general"}, "family": {"family", "general"}, "children": {"children"}}


def public(s, now):
    forecast = s.get("forecast") or {}
    known = forecast.get("basis") == "model"
    held = s.get("pending_placements") or 0      # beds already promised to rescue teams
    reported = s.get("last_reported_at")
    age = (now - datetime.fromisoformat(reported)).total_seconds() / 3600 if reported else None
    return {"code": s["shelter_code"], "name": s["name"], "type": s.get("section"), "purpose": s.get("purpose", "other"),
            "lat": s["lat"], "lon": s["lon"], "approximate": s.get("geocode") != "dusib", "capacity": s.get("capacity"),
            "bedsLikely": max(0, (forecast.get("p10") or 0) - held) if known else None,
            "bedsExpected": max(0, (forecast.get("p50") or 0) - held) if known else None,
            "reportedAt": reported, "old": age is None or age > OLD_HOURS}


def parse(params):
    """Validated search from query-string text."""
    params = params or {}
    try:
        people, lat, lon = int(params.get("people", 1)), float(params["lat"]), float(params["lon"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("people, lat and lon must be numbers") from None
    who = params.get("who", "general")
    if not 1 <= people <= 50:
        raise ValueError("people must be from 1 to 50")
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Valid lat and lon are required")
    if who not in SUITABLE:
        raise ValueError("who must be one of: " + ", ".join(SUITABLE))
    return people, who, lat, lon


def search(shelters, people, who, lat, lon, now=None):
    now = now or datetime.now(timezone.utc)
    items = [public(s, now) for s in shelters if s.get("lat") is not None and s.get("lon") is not None]
    matches = []
    for s in items:
        if s["purpose"] not in SUITABLE[who] or s["bedsExpected"] is None or s["bedsExpected"] < people:
            continue
        sure = s["bedsLikely"] >= people and not s["old"]
        matches.append({"code": s["code"], "distanceKm": round(distance_km(lat, lon, s["lat"], s["lon"]), 1), "likely": sure})
    matches.sort(key=lambda m: (m["distanceKm"], not m["likely"], m["code"]))
    forecasts = [s["forecast"] for s in shelters if (s.get("forecast") or {}).get("basis") == "model"]
    latest = max(forecasts, key=lambda f: f["updated_at"], default={})
    return {"night": latest.get("night"), "updatedAt": latest.get("updated_at"), "withoutLocation": len(shelters) - len(items),
            "shelters": items, "matches": matches[:MAX_MATCHES]}
