"""Public Delhi shelter search: never promise a bed we do not expect, never publish internal fields."""
import base64
import gzip
import json
from datetime import datetime, timezone

import pytest

from handlers import refuar_api
from refuar.night_shelters import parse, search

NOW = datetime(2026, 12, 19, 14, tzinfo=timezone.utc)


def shelter(code, p10=5, p50=8, **kw):
    return {"shelter_code": code, "name": code, "section": "TENT", "purpose": "general", "capacity": 50, "lat": 28.64, "lon": 77.22,
            "geocode": "dusib", "last_reported_at": "2026-12-19T04:00:00+00:00", "pending_placements": 0,
            "forecast": {"basis": "model", "p10": p10, "p50": p50, "p90": 12, "night": "2026-12-19", "updated_at": "2026-12-19T13:30:00+00:00"}, **kw}


def find(items, people=1, who="general"):
    return search(items, people, who, 28.64, 77.22, NOW)


def test_nearest_first_and_full_shelters_left_out():
    r = find([shelter("far", lat=28.70), shelter("near"), shelter("full", 0, 0)])
    assert [m["code"] for m in r["matches"]] == ["near", "far"]
    assert len(r["shelters"]) == 3 and r["night"] == "2026-12-19"


def test_silent_shelter_is_shown_but_never_suggested():
    s = shelter("silent", 0, 0); s["forecast"]["basis"] = "no_recent_report"
    r = find([s])
    assert r["matches"] == [] and r["shelters"][0]["bedsExpected"] is None


def test_beds_held_for_rescue_teams_are_not_offered():
    r = find([shelter("a", 3, 4, pending_placements=2)], people=2)
    assert r["shelters"][0]["bedsLikely"] == 1 and r["matches"][0]["likely"] is False
    assert find([shelter("a", 3, 4, pending_placements=2)], people=3)["matches"] == []


def test_old_report_is_never_called_likely():
    assert find([shelter("a", last_reported_at="2026-12-17T04:00:00+00:00")])["matches"][0]["likely"] is False


@pytest.mark.parametrize("who,expected", [("general", {"general"}), ("women", {"general", "women"}),
                                          ("family", {"general", "family"}), ("children", {"children"})])
def test_only_suitable_shelters(who, expected):
    kinds = ["general", "women", "family", "children", "other"]
    assert {m["code"] for m in find([shelter(k, purpose=k) for k in kinds], who=who)["matches"]} == expected


def test_missing_location_is_counted_not_guessed():
    r = find([shelter("a", lat=None, lon=None)])
    assert r["shelters"] == [] and r["withoutLocation"] == 1


@pytest.mark.parametrize("bad", [{}, {"lat": "x", "lon": "1"}, {"lat": "nan", "lon": "77"}, {"lat": "28", "lon": "77", "people": "0"},
                                 {"lat": "28", "lon": "77", "who": "all"}])
def test_bad_search_rejected(bad):
    with pytest.raises(ValueError):
        parse(bad)


def test_public_route_needs_no_login_and_hides_internal_fields(monkeypatch):
    monkeypatch.setattr(refuar_api, "all_night_shelters", lambda: [shelter("a", history_7d=[1], nsid="9")])
    r = refuar_api.handler({"rawPath": "/night-shelters", "queryStringParameters": {"lat": "28.6", "lon": "77.2"},
                            "requestContext": {"http": {"method": "GET"}}}, None)
    body = json.loads(r["body"])
    assert r["statusCode"] == 200 and set(body["shelters"][0]) == {
        "code", "name", "type", "purpose", "lat", "lon", "approximate", "capacity", "bedsLikely", "bedsExpected", "reportedAt", "old"}


def test_reply_is_compressed_only_when_the_browser_accepts_it(monkeypatch):
    monkeypatch.setattr(refuar_api, "all_night_shelters", lambda: [shelter("a")])
    event = {"rawPath": "/night-shelters", "queryStringParameters": {"lat": "28.6", "lon": "77.2"}, "requestContext": {"http": {"method": "GET"}}}
    plain = refuar_api.handler(event, None)
    packed = refuar_api.handler({**event, "headers": {"accept-encoding": "gzip, br"}}, None)
    assert packed["isBase64Encoded"] and packed["headers"]["Content-Encoding"] == "gzip"
    assert json.loads(gzip.decompress(base64.b64decode(packed["body"]))) == json.loads(plain["body"])
