"""REFUAR safety-critical matching and alert checks."""
from datetime import datetime, timezone

from refuar.core import alerts, recommend


NOW = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)


def shelter(id, *, status="OPEN", occupied=5, capacity=20, accessible=True, lat=19.076):
    return {"shelterId": id, "name": id, "latitude": lat, "longitude": 72.8777,
            "totalCapacity": capacity, "occupied": occupied, "status": status,
            "facilities": {"medicalAid": True, "wheelchairAccessible": accessible,
                           "drinkingWater": True, "sanitation": True},
            "resources": {"foodServings": 2, "waterLitres": 1, "blankets": 10},
            "lastUpdated": "2026-12-18T11:00:00Z", "version": 0}


def test_full_closed_and_inaccessible_never_recommended():
    shelters = [shelter("good"), shelter("full", occupied=20),
                shelter("closed", status="CLOSED"), shelter("stairs", accessible=False)]
    req = {"familySize": 4, "latitude": 19.076, "longitude": 72.8777,
           "requiredFacilities": ["wheelchairAccessible"]}
    assert [r["shelter"]["shelterId"] for r in recommend(shelters, req, NOW)] == ["good"]


def test_operator_capacity_change_changes_recommendation():
    first, second = shelter("near"), shelter("far", lat=19.1)
    req = {"familySize": 4, "latitude": 19.076, "longitude": 72.8777, "requiredFacilities": []}
    assert recommend([first, second], req, NOW)[0]["shelter"]["shelterId"] == "near"
    first["status"] = "FULL"
    assert recommend([first, second], req, NOW)[0]["shelter"]["shelterId"] == "far"


def test_shortage_alerts_include_deficits():
    found = alerts([shelter("s1")])
    assert {(a["resource"], a["deficit"]) for a in found} == {("waterLitres", 9), ("foodServings", 3)}
