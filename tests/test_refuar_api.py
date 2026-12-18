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
        assert kwargs["ConditionExpression"] == "#v = :old"
        assert kwargs["ExpressionAttributeValues"][":old"] == 2
        return {"Attributes": {**self.item, "occupied": 6, "version": 3}}


def event(sub="owner", groups="[operator]"):
    return {"requestContext": {"authorizer": {"jwt": {"claims": {"sub": sub, "cognito:groups": groups}}}}}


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
