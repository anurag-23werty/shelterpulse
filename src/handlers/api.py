"""HTTP API (API Gateway HTTP API + Cognito JWT).  OWNER: M3
Routes are listed in docs/CONTRACTS.md.
"""
import datetime as dt
import json
import uuid
from botocore.exceptions import ClientError

from staff_identity import principal

from shelterpulse import authz, new_report, optimiser, scoring, weather
from shelterpulse.ddb import scan_all, table, to_ddb, from_ddb
from shelterpulse.opensearch_client import shelters_near


def resp(code, body):
    return {"statusCode": code, "headers": {"Content-Type": "application/json"},
            "body": json.dumps(body, default=str)}


def now():
    return dt.datetime.now(dt.timezone.utc)


def audit(user, action, detail):
    t = now()
    table("audit").put_item(Item=to_ddb({"day": t.date().isoformat(), "sk": f"{t.isoformat()}#{uuid.uuid4().hex[:6]}",
                                         "actor": user["sub"], "role": user["role"], "action": action, "detail": detail}))


def wx_for(lat, lon, wx_items):
    w = wx_items.get(weather.nearest_point(lat, lon))
    if not w:
        return {"min_app_temp_6h": 8.0, "wind": 0.0, "fog": False}
    return weather.summarise_next_hours(w["hours"], now().isoformat())


def rescore(reports, wx_items):
    out = []
    for r in reports:
        waited = (now() - dt.datetime.fromisoformat(r["created_at"])).total_seconds() / 60
        wx = wx_for(r["lat"], r["lon"], wx_items)
        res = scoring.score(r, wx, waited)
        r.update(res)
        r["explanation"] = scoring.explain(res, r, wx, waited)
        out.append(r)
    return sorted(out, key=lambda x: (-int(x["critical"]), -x["score"]))


# ---------------------------------------------------------------- routes
def create_report(user, body):
    if user["role"] != "coordinator":
        return resp(403, {"error": "coordinators only"})
    try:
        r = new_report.parse(body)
    except ValueError as exc:
        return resp(400, {"error": str(exc)})
    r.update({"report_id": "r_" + uuid.uuid4().hex[:8], "status": "open", "created_at": now().isoformat(),
              "ttl": int(now().timestamp()) + 7 * 86400})
    table("reports").put_item(Item=to_ddb(r))
    audit(user, "create_report", r["report_id"])
    return resp(201, r)


def open_reports():
    t = table("reports")
    items = t.query(IndexName="by_status", KeyConditionExpression="#s = :o",
                    ExpressionAttributeNames={"#s": "status"},
                    ExpressionAttributeValues={":o": "open"})["Items"]
    return from_ddb(items)


def get_queue(user):
    if user["role"] != "coordinator":
        return resp(403, {"error": "coordinators only"})
    wx_items = {w["point"]: w for w in scan_all("weather")}
    return resp(200, rescore(open_reports(), wx_items))


def plan_dispatch(user):
    if user["role"] != "coordinator":
        return resp(403, {"error": "coordinators only"})
    wx_items = {w["point"]: w for w in scan_all("weather")}
    reports = rescore(open_reports(), wx_items)
    teams = scan_all("teams")
    shelters = scan_all("shelters")
    denied = []

    def allowed(report, shelter):
        ok, why = authz.can_assign(user, report, shelter)
        if not ok:
            denied.append({"report": report["report_id"], "shelter": shelter["shelter_code"], "why": why})
        return ok, why

    items = optimiser.plan(reports, teams, lambda r: shelters_near(r["lat"], r["lon"], shelters), allowed)
    audit(user, "plan_dispatch", {"items": len(items), "cedar_denies": len(denied)})
    return resp(200, {"plan": items, "cedar_denies": denied})


def confirm_dispatch(user, body):
    if user["role"] != "coordinator":
        return resp(403, {"error": "coordinators only"})
    created = []
    for item in body.get("plan", []):
        if not item.get("team"):
            continue
        report = from_ddb(table("reports").get_item(Key={"report_id": item["report"]}).get("Item") or {})
        beds = report.get("group_size") or 1
        a = {"assignment_id": "a_" + uuid.uuid4().hex[:8], "beds": beds, "team_id": item["team"], "report_id": item["report"],
             "shelter_code": item["shelter"], "eta_min": item.get("eta_min"), "status": "assigned",
             "timeline": [{"status": "assigned", "at": now().isoformat()}]}
        table("assignments").put_item(Item=to_ddb(a))
        table("reports").update_item(Key={"report_id": item["report"]},
                                     UpdateExpression="SET #s=:a, assigned_team=:t",
                                     ExpressionAttributeNames={"#s": "status"},
                                     ExpressionAttributeValues={":a": "assigned", ":t": item["team"]})
        table("teams").update_item(Key={"team_id": item["team"]}, UpdateExpression="SET #s=:b",
                                   ExpressionAttributeNames={"#s": "status"}, ExpressionAttributeValues={":b": "busy"})
        table("shelters").update_item(Key={"shelter_code": item["shelter"]},
                                      UpdateExpression="ADD pending_placements :beds",
                                      ExpressionAttributeValues={":beds": beds})
        created.append(a)
    audit(user, "confirm_dispatch", [a["assignment_id"] for a in created])
    return resp(201, created)


def get_teams(user):
    """Every team, with the job it is on. Coordinators only."""
    if user["role"] != "coordinator":
        return resp(403, {"error": "coordinators only"})
    out = []
    for team in sorted(scan_all("teams"), key=lambda t: t["team_id"]):
        row = {"team_id": team["team_id"], "status": team["status"], "seats": team.get("seats"), "job": None}
        if team["status"] != "free":
            rows = from_ddb(table("assignments").query(IndexName="by_team", KeyConditionExpression="team_id = :t",
                                                       ExpressionAttributeValues={":t": team["team_id"]})["Items"])
            active = [a for a in rows if a["status"] in ("assigned", "accepted", "on_site")]
            if active:
                a = max(active, key=lambda a: a["timeline"][-1]["at"])
                shelter = from_ddb(table("shelters").get_item(Key={"shelter_code": a["shelter_code"]}).get("Item") or {})
                row["job"] = {"report_id": a["report_id"], "status": a["status"], "since": a["timeline"][-1]["at"],
                              "shelter": shelter.get("name") or a["shelter_code"], "people": a.get("beds", 1)}
        out.append(row)
    return resp(200, out)


def my_assignments(user):
    if user["role"] != "field_team" or not user["team"]:
        return resp(403, {"error": "Assigned field-team access required"})
    items = from_ddb(table("assignments").query(IndexName="by_team", KeyConditionExpression="team_id = :t",
                                                ExpressionAttributeValues={":t": user["team"]})["Items"])
    visible = []
    for a in items:
        rep = from_ddb(table("reports").get_item(Key={"report_id": a["report_id"]}).get("Item", {}))
        if rep and authz.can_view_report(user, rep):
            a["report"] = rep
            visible.append(a)
    return resp(200, visible)


def update_assignment(user, assignment_id, body):
    if user["role"] != "field_team" or not user["team"]:
        return resp(403, {"error": "Assigned field-team access required"})
    a = from_ddb(table("assignments").get_item(Key={"assignment_id": assignment_id}).get("Item"))
    if not a:
        return resp(404, {"error": "not found"})
    rep = {"report_id": a["report_id"], "assigned_team": a["team_id"]}
    if a["team_id"] != user["team"] or not authz.can_view_report(user, rep):
        audit(user, "update_denied", assignment_id)
        return resp(403, {"error": "not your assignment (Cedar)"})
    status = body.get("status")
    if status not in ("accepted", "on_site", "placed", "not_found"):
        return resp(400, {"error": "Invalid assignment status"})
    transitions = {"assigned": {"accepted"}, "accepted": {"on_site", "not_found"}, "on_site": {"placed", "not_found"}}
    if status not in transitions.get(a["status"], set()):
        return resp(409, {"error": "Invalid assignment status transition"})
    try:
        table("assignments").update_item(
            Key={"assignment_id": assignment_id},
            UpdateExpression="SET #s=:s, timeline=list_append(timeline, :e)",
            ConditionExpression="#s=:previous AND team_id=:team",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues=to_ddb({
                ":s": status, ":previous": a["status"], ":team": user["team"],
                ":e": [{"status": status, "at": now().isoformat()}],
            }),
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return resp(409, {"error": "Assignment changed; refresh and retry"})
        raise
    if status in ("placed", "not_found"):
        table("reports").update_item(Key={"report_id": a["report_id"]}, UpdateExpression="SET #s=:s",
                                     ExpressionAttributeNames={"#s": "status"}, ExpressionAttributeValues={":s": status})
        table("teams").update_item(Key={"team_id": a["team_id"]}, UpdateExpression="SET #s=:f",
                                   ExpressionAttributeNames={"#s": "status"}, ExpressionAttributeValues={":f": "free"})
        beds = a.get("beds", 1)     # the beds held when this was dispatched; released even if nobody was found
        table("shelters").update_item(Key={"shelter_code": a["shelter_code"]},
                                      UpdateExpression="ADD pending_placements :release, last_night_occ :arrived",
                                      ExpressionAttributeValues={":release": -beds, ":arrived": beds if status == "placed" else 0})
    audit(user, "update_assignment", {"id": assignment_id, "status": status})
    return resp(200, {"ok": True})


def get_shelters(user):
    return resp(200, scan_all("shelters"))


def get_audit(user):
    if user["role"] != "coordinator":
        return resp(403, {"error": "coordinators only"})
    items = table("audit").query(KeyConditionExpression="#d = :d", ExpressionAttributeNames={"#d": "day"},
                                 ExpressionAttributeValues={":d": now().date().isoformat()},
                                 ScanIndexForward=False, Limit=100)["Items"]
    return resp(200, from_ddb(items))


def sim_compare(user):
    import pathlib
    p = pathlib.Path(__file__).resolve().parent / "sim_results.json"  # M2 copies sim/results.json here
    return resp(200, json.loads(p.read_text()) if p.exists() else {"error": "no results yet"})


def handler(event, context):
    claims, groups = principal(event)
    if not claims:
        return resp(401, {"error": "Authentication required"})
    user = authz.user_from_claims(claims, groups)
    if not user["role"]:
        return resp(403, {"error": "Rescue access required"})
    method = event.get("requestContext", {}).get("http", {}).get("method", "GET")
    path = event.get("rawPath", "/")
    body = json.loads(event.get("body") or "{}")
    try:
        if method == "POST" and path == "/reports":
            return create_report(user, body)
        if method == "GET" and path == "/queue":
            return get_queue(user)
        if method == "POST" and path == "/dispatch/plan":
            return plan_dispatch(user)
        if method == "POST" and path == "/dispatch/confirm":
            return confirm_dispatch(user, body)
        if method == "GET" and path == "/teams":
            return get_teams(user)
        if method == "GET" and path == "/my/assignments":
            return my_assignments(user)
        if method == "POST" and path.startswith("/assignments/") and path.endswith("/status"):
            return update_assignment(user, path.split("/")[2], body)
        if method == "GET" and path == "/shelters":
            return get_shelters(user)
        if method == "GET" and path == "/audit":
            return get_audit(user)
        if method == "GET" and path == "/sim/compare":
            return sim_compare(user)
        return resp(404, {"error": f"no route {method} {path}"})
    except Exception as e:  # keep the demo alive; details go to CloudWatch logs
        print("ERROR", repr(e))
        return resp(500, {"error": str(e)})
