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
