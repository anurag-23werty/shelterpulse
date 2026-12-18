import pytest
from sim.compare import POLICIES, run_night
from sim.simulate_night import SHIFT_MIN, inputs, make_night, make_reports


def test_inputs_come_from_measured_data():
    i = inputs()
    assert len(i["nights"]) > 100 and len(i["teams"]) >= 12 and len(i["sites"]) > 50
    assert 0 < i["not_found"] < i["refused"] < 0.5


def test_night_keeps_the_real_rescue_count_and_is_reproducible():
    reports, night = make_night(3)
    assert (reports, night) == make_night(3) and all(0 <= r["t"] <= SHIFT_MIN for r in reports)
    people = sum(r["group_size"] for r in reports if r["outcome"] == "placed")
    target = night["people"] * len(inputs()["teams"]) / night["teams"]
    assert target <= people < target + 8        # overshoot is at most one family


@pytest.mark.parametrize("policy", POLICIES)
def test_policy_run_is_consistent(policy):
    r = run_night(5, policy, 14)
    assert r == run_night(5, policy, 14)
    assert r["reports"] == len(make_night(5)[0]) and r["placed"] > 0 and 0 <= r["hp_over_30_pct"] <= 100


def test_demo_reports_are_labelled_and_in_delhi():
    rs = make_reports(20, seed=7)
    assert all(r["synthetic"] and 28.3 < r["lat"] < 29 and 76.8 < r["lon"] < 77.5 for r in rs)
