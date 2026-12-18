from handlers import api


def event(path, group=None, team=None, method="GET", body=None):
    claims = {"sub": "staff", "token_use": "id", "cognito:groups": [group]} if group else {}
    if team:
        claims["custom:team"] = team
    return {"rawPath": path, "body": body,
            "requestContext": {"http": {"method": method}, "authorizer": {"jwt": {"claims": claims}}}}


def test_rescue_routes_require_authenticated_role():
    assert api.handler(event("/shelters"), None)["statusCode"] == 401
    assert api.handler(event("/shelters", "operator"), None)["statusCode"] == 403
    assert api.handler(event("/queue", "field_team", "team_a"), None)["statusCode"] == 403


def test_assignment_listing_requires_field_team_role_and_team():
    assert api.handler(event("/my/assignments", "coordinator"), None)["statusCode"] == 403
    assert api.handler(event("/my/assignments", "field_team"), None)["statusCode"] == 403


def test_field_team_cannot_update_another_teams_assignment(monkeypatch):
    class Assignments:
        def get_item(self, **kwargs):
            return {"Item": {"team_id": "team_b", "report_id": "r_1"}}

    monkeypatch.setattr(api, "table", lambda name: Assignments())
    monkeypatch.setattr(api, "audit", lambda *args: None)
    request = event("/assignments/a_1/status", "field_team", "team_a", "POST", '{"status":"accepted"}')
    assert api.handler(request, None)["statusCode"] == 403
