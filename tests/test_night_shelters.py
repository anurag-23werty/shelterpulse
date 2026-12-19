"""Public Delhi shelter search: never promise a bed we do not expect, never publish internal fields."""
import base64
import gzip
import json
from datetime import datetime, timezone

import pytest

from handlers import refuar_api
from refuar.night_shelters import overview, parse, search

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


def test_overview_adds_up_and_never_counts_silent_shelters_as_space():
    silent = shelter("silent", 0, 0, district="East", last_night_occ=None); silent["forecast"]["basis"] = "no_recent_report"
    r = overview([shelter("a", 20, 30, district="East", last_night_occ=20), shelter("b", 0, 2, district="North", last_night_occ=48),
                  shelter("c", 0, 0, district="North", last_night_occ=60), silent], NOW)
    assert r["total"] == {"shelters": 4, "reporting": 3, "capacity": 150, "occupied": 128, "bedsExpected": 32, "nearlyFull": 2, "overCapacity": 1, "bedsUnknown": 0}
    assert [d["name"] for d in r["districts"]] == ["North", "East"]           # tightest district first
    assert [s["code"] for s in r["full"]] == ["c", "b"] and [s["code"] for s in r["silent"]] == ["silent"]
    assert r["silent"][0]["occupied"] is None


def test_overview_without_data_does_not_crash():
    assert overview([])["total"]["shelters"] == 0
    assert overview([shelter("a", capacity=None, last_night_occ=None)])["total"]["capacity"] == 0


@pytest.mark.parametrize("group,code", [(None, 401), ("field_team", 403), ("operator", 403), ("ngo", 200), ("ngo_viewer", 200), ("coordinator", 200)])
def test_overview_needs_an_ngo_or_coordinator_login(monkeypatch, group, code):
    monkeypatch.setattr(refuar_api, "all_night_shelters", lambda: [shelter("a")])
    claims = {"sub": "x", "token_use": "id", "cognito:groups": [group]} if group else {}
    event = {"rawPath": "/night-overview", "requestContext": {"http": {"method": "GET"}, "authorizer": {"jwt": {"claims": claims}}}}
    assert refuar_api.handler(event, None)["statusCode"] == code


def test_overview_counts_shelters_that_have_no_location_field():
    s = shelter("a"); del s["lat"], s["lon"]
    assert overview([s])["total"]["bedsExpected"] == 8 and find([s])["withoutLocation"] == 1


def test_shelter_without_a_listed_bed_count_is_not_called_full():
    r = overview([shelter("a", 0, 0, capacity=0, last_night_occ=206)])
    assert r["full"] == [] and r["total"]["overCapacity"] == 0 and r["total"]["bedsUnknown"] == 1
