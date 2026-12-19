"""New rescue call: from the form to the queue, the dispatch plan and the beds held at the shelter."""
import json

import boto3
import pytest

from handlers import api
from shelterpulse import authz, ddb, new_report

moto = pytest.importorskip("moto")
CALL = {"lat": 28.64, "lon": 77.22, "age_group": "elderly", "gender": "female", "group_size": 2, "is_family": False,
        "with_child": False, "injured_or_unwell": True, "cover_type": "open", "repeat_sighting": False}


def call(method, path, body=None, group="coordinator", team=None):
    claims = {"sub": "staff", "token_use": "id", "cognito:groups": [group], **({"custom:team": team} if team else {})}
    r = api.handler({"rawPath": path, "body": json.dumps(body) if body is not None else None,
                     "requestContext": {"http": {"method": method}, "authorizer": {"jwt": {"claims": claims}}}}, None)
    return r["statusCode"], json.loads(r["body"])


@pytest.fixture
def tables(monkeypatch):
    for k in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        monkeypatch.setenv(k, "x")
    with moto.mock_aws():
        db = boto3.resource("dynamodb", region_name="ap-south-1")

        def make(name, key, sort=None, index=None):
            names = [n for n in (key, sort, index and index[1]) if n]
            db.create_table(TableName=name, BillingMode="PAY_PER_REQUEST",
                            AttributeDefinitions=[{"AttributeName": n, "AttributeType": "S"} for n in names],
                            KeySchema=[{"AttributeName": key, "KeyType": "HASH"}] + ([{"AttributeName": sort, "KeyType": "RANGE"}] if sort else []),
                            **({"GlobalSecondaryIndexes": [{"IndexName": index[0], "KeySchema": [{"AttributeName": index[1], "KeyType": "HASH"}],
                                                            "Projection": {"ProjectionType": "ALL"}}]} if index else {}))
        make("Reports", "report_id", index=("by_status", "status"))
        make("Assignments", "assignment_id", index=("by_team", "team_id"))
        make("Shelters", "shelter_code"), make("Teams", "team_id"), make("Weather", "point"), make("AuditLog", "day", "sk")
        monkeypatch.setattr(ddb, "_ddb", db)
        db.Table("Teams").put_item(Item={"team_id": "team_1", "lat": 28, "lon": 77, "status": "free"})
        db.Table("Shelters").put_item(Item=ddb.to_ddb({"shelter_code": "013", "name": "Near", "purpose": "general", "lat": 28.645, "lon": 77.225,
                                                      "capacity": 50, "pending_placements": 0, "last_night_occ": 10, "forecast": {"p10": 9, "p50": 12, "p90": 15}}))
        yield db


def held(db):
    return int(db.Table("Shelters").get_item(Key={"shelter_code": "013"})["Item"]["pending_placements"])


@pytest.mark.parametrize("last", ["placed", "not_found"])
def test_call_goes_from_form_to_rescue(tables, last):
    code, saved = call("POST", "/reports", {**CALL, "name": "must not be stored"})
    assert code == 201 and "name" not in saved
    queue = call("GET", "/queue")[1]
    assert [r["report_id"] for r in queue] == [saved["report_id"]] and queue[0]["score"] > 0
    plan = call("POST", "/dispatch/plan", {})[1]["plan"]
    assert plan[0]["team"] == "team_1" and plan[0]["shelter"] == "013"
    job = call("POST", "/dispatch/confirm", {"plan": plan})[1][0]
    assert held(tables) == 2                      # one bed for each person, not one per call
    for status in ("accepted", "on_site", last):
        assert call("POST", f"/assignments/{job['assignment_id']}/status", {"status": status}, "field_team", "team_1")[0] == 200
    assert held(tables) == 0


def test_teams_page_follows_the_job(tables):
    def team():
        code, rows = call("GET", "/teams")
        assert code == 200 and len(rows) == 1
        return rows[0]
    assert team()["status"] == "free" and team()["job"] is None
    saved = call("POST", "/reports", CALL)[1]
    job = call("POST", "/dispatch/confirm", {"plan": call("POST", "/dispatch/plan", {})[1]["plan"]})[1][0]
    for status in ("assigned", "accepted", "on_site"):
        if status != "assigned":
            call("POST", f"/assignments/{job['assignment_id']}/status", {"status": status}, "field_team", "team_1")
        now = team()
        assert now["status"] == "busy" and now["job"]["status"] == status
        assert (now["job"]["report_id"], now["job"]["shelter"], now["job"]["people"]) == (saved["report_id"], "Near", 2)
    call("POST", f"/assignments/{job['assignment_id']}/status", {"status": "placed"}, "field_team", "team_1")
    assert team()["status"] == "free" and team()["job"] is None


@pytest.mark.parametrize("group", ["field_team", "ngo", "ngo_viewer"])
def test_only_coordinators_can_see_teams(tables, group):
    assert call("GET", "/teams", None, group, "team_1")[0] == 403


def test_only_coordinators_can_add_calls(tables):
    assert call("POST", "/reports", CALL, "field_team", "team_1")[0] == 403


@pytest.mark.parametrize("wrong", [{"lat": None}, {"lat": "28.6"}, {"lat": 19.07}, {"lon": float("nan")}, {"group_size": 0}, {"group_size": 5},
                                   {"group_size": True}, {"age_group": "old"}, {"gender": None}, {"cover_type": ""}, {"injured_or_unwell": "yes"},
                                   {"is_family": True, "group_size": 1}, {"is_family": True, "age_group": "child"}, {"with_child": True, "group_size": 1}])
def test_bad_call_is_refused_and_not_saved(tables, wrong):
    assert call("POST", "/reports", {**CALL, **wrong})[0] == 400
    assert call("GET", "/queue")[1] == []


def test_missing_details_are_refused():
    with pytest.raises(ValueError):
        new_report.parse({})


@pytest.mark.parametrize("gender,purpose", [("unknown", "women"), ("female", "other"), ("male", "other")])
def test_unsuitable_shelters_are_never_matched(gender, purpose):
    user = {"sub": "c", "role": "coordinator"}
    assert authz.can_assign(user, {**CALL, "gender": gender}, {"shelter_code": "1", "purpose": purpose})[0] is False
