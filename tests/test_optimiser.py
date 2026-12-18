from shelterpulse.opensearch_client import shelters_near
from shelterpulse.optimiser import plan


def allow_all(report, shelter):
    return True, "ok"


def test_each_team_gets_distinct_report_and_urgent_first():
    teams = [{"team_id": "t1", "lat": 28.60, "lon": 77.20, "status": "free"},
             {"team_id": "t2", "lat": 28.70, "lon": 77.20, "status": "free"}]
    reports = [{"report_id": "near_t1", "lat": 28.601, "lon": 77.201, "score": 80, "group_size": 1},
               {"report_id": "near_t2", "lat": 28.701, "lon": 77.201, "score": 85, "group_size": 1},
               {"report_id": "low", "lat": 28.65, "lon": 77.20, "score": 20, "group_size": 1}]
    shelters = [{"shelter_code": "001", "lat": 28.605, "lon": 77.205, "forecast": {"p10": 5, "p90": 9}},
                {"shelter_code": "002", "lat": 28.705, "lon": 77.205, "forecast": {"p10": 5, "p90": 9}}]
    out = plan(reports, teams, lambda r: shelters, allow_all)
    got = {i["team"]: i["report"] for i in out if i["team"]}
    assert got == {"t1": "near_t1", "t2": "near_t2"}


def test_full_shelter_triggers_escalation():
    teams = [{"team_id": "t1", "lat": 28.6, "lon": 77.2, "status": "free"}]
    reports = [{"report_id": "r", "lat": 28.6, "lon": 77.2, "score": 90, "group_size": 1}]
    shelters = [{"shelter_code": "001", "lat": 28.6, "lon": 77.2, "forecast": {"p10": 0, "p90": 2}}]
    out = plan(reports, teams, lambda r: shelters, allow_all)
    assert out[0]["team"] is None and "escalate" in out[0]["reasons"][-1]


TEAM = [{"team_id": "t1", "lat": 28.6, "lon": 77.2, "status": "free"}]
REPORT = {"report_id": "r", "lat": 28.6, "lon": 77.2, "score": 90, "group_size": 1}


def shelter(code, lat, p10, p50, **kw):
    return {"shelter_code": code, "lat": lat, "lon": 77.2, "forecast": {"p10": p10, "p50": p50, "p90": p50 + 2}, **kw}


def test_likely_bed_is_used_only_when_no_safe_bed_exists():
    near_likely, far_safe = shelter("001", 28.601, 0, 3), shelter("002", 28.63, 2, 4)
    assert plan([REPORT], TEAM, lambda r: [near_likely, far_safe], allow_all)[0]["shelter"] == "002"
    item = plan([REPORT], TEAM, lambda r: [near_likely], allow_all)[0]
    assert item["team"] == "t1" and item["shelter"] == "001" and any("call ahead" in x for x in item["reasons"])


def test_likely_bed_respects_policy_group_size_and_pending_placements():
    def plan_for(s, allowed=allow_all, size=1):
        return plan([{**REPORT, "group_size": size}], TEAM, lambda r: [s], allowed)[0]["team"]
    assert plan_for(shelter("001", 28.6, 0, 3), lambda r, s: (False, "women-only")) is None
    assert plan_for(shelter("001", 28.6, 0, 3), size=4) is None
    assert plan_for(shelter("001", 28.6, 0, 3, pending_placements=3)) is None


def test_denied_shelter_is_checked_once():
    seen = []
    plan([REPORT], TEAM, lambda r: [shelter("001", 28.6, 2, 3), shelter("002", 28.6, 0, 3)],
         lambda r, s: (seen.append(s["shelter_code"]), (False, "no"))[1])
    assert sorted(seen) == ["001", "002"]


def test_full_and_silent_shelters_do_not_hide_an_empty_one():
    crowd = [shelter(f"{i:03}", 28.6 + i * 1e-4, 0, 0) for i in range(1, 31)]
    empty = shelter("900", 28.61, 40, 48)
    promised = shelter("901", 28.605, 1, 2, pending_placements=2)
    near = shelters_near(28.6, 77.2, crowd + [promised, empty])
    assert [s["shelter_code"] for s in near] == ["900"]
    assert plan([REPORT], TEAM, lambda r: near, allow_all)[0]["shelter"] == "900"
