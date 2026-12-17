"""Cedar authorization.  OWNER: M3"""
import pathlib
import cedarpy

POLICIES = (pathlib.Path(__file__).parent / "policies" / "shelterpulse.cedar").read_text()


def _user_entities(user):
    return [
        {"uid": {"type": "User", "id": user["sub"]}, "attrs": {"team": user.get("team", "")},
         "parents": [{"type": "Role", "id": user["role"]}]},
        {"uid": {"type": "Role", "id": user["role"]}, "attrs": {}, "parents": []},
    ]


def _check(user, action, resource_type, resource_id, resource_attrs, context):
    req = {"principal": f'User::"{user["sub"]}"', "action": f'Action::"{action}"',
           "resource": f'{resource_type}::"{resource_id}"', "context": context}
    entities = _user_entities(user) + [
        {"uid": {"type": resource_type, "id": resource_id}, "attrs": resource_attrs, "parents": []}]
    res = cedarpy.is_authorized(req, POLICIES, entities)
    return res.allowed, res.diagnostics


def group_context(report):
    adult = report.get("age_group") in ("adult", "elderly")
    size = int(report.get("group_size", 1))
    return {
        "has_adult_male": adult and report.get("gender") == "male",
        "adult_count": (size if report.get("age_group") != "child" else 0) if not report.get("is_family") else max(1, size - 1),
        "is_family": bool(report.get("is_family")),
    }


def can_assign(user, report, shelter):
    ok, diag = _check(user, "assignShelter", "Shelter", shelter["shelter_code"],
                      {"purpose": shelter.get("purpose", "general")}, group_context(report))
    return ok, ("allowed" if ok else f"{shelter.get('purpose')} shelter not eligible for this group (Cedar)")


def can_view_report(user, report):
    ok, _ = _check(user, "viewReport", "Report", report["report_id"],
                   {"assigned_team": report.get("assigned_team", "")}, {})
    return ok


def user_from_claims(claims):
    groups = claims.get("cognito:groups", "")
    if isinstance(groups, str):
        groups = groups.strip("[]").replace(",", " ").split()
    role = "coordinator" if "coordinator" in groups else "field_team" if "field_team" in groups else "ngo_viewer"
    return {"sub": claims.get("sub", "anon"), "role": role, "team": claims.get("custom:team", "")}
