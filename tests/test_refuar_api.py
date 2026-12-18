import json

from handlers import refuar_api


class FakeTable:
    def __init__(self):
        self.item = {"shelterId": "SH001", "name": "Test shelter", "totalCapacity": 10,
                     "occupied": 3, "status": "OPEN", "version": 2, "operatorSub": "owner",
                     "lastUpdated": "2026-12-18T10:00:00Z", "resources": {"foodServings": 5}}
        self.writes = 0

    def get_item(self, **_):
        return {"Item": self.item}

    def update_item(self, **kwargs):
        self.writes += 1
        assert kwargs["ConditionExpression"] == "#v = :old AND #owner = :owner"
        assert kwargs["ExpressionAttributeValues"][":owner"] == "owner"
        assert kwargs["ExpressionAttributeValues"][":old"] == 2
        return {"Attributes": {**self.item, "occupied": 6, "version": 3}}


def event(sub="owner", groups="[operator]"):
    return {"requestContext": {"authorizer": {"jwt": {"claims": {"sub": sub, "token_use": "id", "cognito:groups": groups}}}}}


def test_operator_must_own_shelter(monkeypatch):
    fake = FakeTable()
    monkeypatch.setattr(refuar_api, "table", lambda: fake)
    result = refuar_api.update(event(sub="other"), "SH001", {"version": 2, "occupied": 6})
    assert result["statusCode"] == 403
    assert fake.writes == 0


def test_stale_version_rejected_before_write(monkeypatch):
    fake = FakeTable()
    monkeypatch.setattr(refuar_api, "table", lambda: fake)
    result = refuar_api.update(event(), "SH001", {"version": 1, "occupied": 6})
    assert result["statusCode"] == 409
    assert fake.writes == 0


def test_valid_update_uses_conditional_write(monkeypatch):
    fake = FakeTable()
    monkeypatch.setattr(refuar_api, "table", lambda: fake)
    result = refuar_api.update(event(), "SH001", {"version": 2, "occupied": 6})
    assert result["statusCode"] == 200
    assert json.loads(result["body"])["availableCapacity"] == 4
    assert fake.writes == 1



def test_operator_lists_only_assigned_shelters(monkeypatch):
    own = FakeTable().item
    monkeypatch.setattr(refuar_api, "all_shelters", lambda: [own, {**own, "shelterId": "SH002", "operatorSub": "other"}])
    request = event()
    request["rawPath"] = "/me/shelters"
    result = refuar_api.handler(request, None)
    assert result["statusCode"] == 200
    assert [record["shelterId"] for record in json.loads(result["body"])] == ["SH001"]


def test_ngo_cannot_list_operator_shelters():
    request = event(groups="[ngo_viewer]")
    request["rawPath"] = "/me/shelters"
    assert refuar_api.handler(request, None)["statusCode"] == 403


def test_private_route_rejects_unverified_claims():
    request = {"rawPath": "/me/shelters", "body": '{"sub":"owner","cognito:groups":["operator"]}'}
    assert refuar_api.handler(request, None)["statusCode"] == 401
